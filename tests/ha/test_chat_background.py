"""Test private wallpapers through Home Assistant's HTTP and station APIs."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

from aiohttp.test_utils import TestClient
from PIL import Image
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from pytest_homeassistant_custom_component.typing import WebSocketGenerator
from test_live_transcripts import _card

from custom_components.chatassistant.chat_background import (
    MAX_BYTES,
    MAX_OVERRIDES,
    Backgrounds,
    background_store,
)
from custom_components.chatassistant.const import CONF_CHILD_MESSENGER, DOMAIN
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.privacy import UrlCipher
from custom_components.chatassistant.runtime_data import require_runtime_data
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util.file import WriteError

URL = "/api/chatassistant/chat_background"
type ClientFactory = Callable[[str | None], Awaitable[TestClient]]
_REAL_STORE_METHODS = (Store._async_load, Store._async_write_data, Store.async_remove)


@pytest.fixture
def disk_store(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Keep real atomic writes for wallpaper storage only."""
    storage = background_store(hass).storage
    for method in _REAL_STORE_METHODS:
        monkeypatch.setattr(storage, method.__name__, method.__get__(storage))
    monkeypatch.setattr(storage, "path", str(tmp_path / "backgrounds"))


def headers(
    kind: str = "default",
    chat: str = "",
    station: str = "",
    module: str = "",
    opacity: int = 25,
) -> dict[str, str]:
    """Send only scope and opacity, never a filename or owner ID."""
    return {
        "X-ChatAssistant-Background": urlencode(
            {"kind": kind, "chat": chat, "station": station, "module": module}
        ),
        "X-ChatAssistant-Opacity": str(opacity),
    }


def picture(color: str = "red", size: tuple[int, int] = (40, 20)) -> bytes:
    """Make a synthetic JPEG carrying metadata that must not be retained."""
    output = BytesIO()
    with Image.new("RGB", size, color) as image:
        exif = Image.Exif()
        exif[270] = "synthetic metadata"
        image.save(output, format="JPEG", exif=exif)
    return output.getvalue()


@pytest.fixture
async def entry(hass: HomeAssistant, hass_read_only_user: MockUser) -> MockConfigEntry:
    """Set up the integration with a restricted Telegram profile."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DOMAIN,
        options={
            CONF_CHILD_MESSENGER: {
                "user": hass_read_only_user.id,
                "account": 123,
                "contacts": {"allowed": "Synthetic contact"},
            },
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    return entry


async def test_private_default_and_durable_removal(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_client_no_auth: Callable[[], Awaitable[TestClient]],
    hass_access_token: str,
    hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Only the bearer-token owner receives the image, including after reload."""
    store = background_store(hass)
    # Restore real disk I/O for this Store only; other HA fixtures keep their mocks.
    for method in _REAL_STORE_METHODS:
        monkeypatch.setattr(
            store.storage, method.__name__, method.__get__(store.storage)
        )
    path = tmp_path / "backgrounds"
    monkeypatch.setattr(store.storage, "path", str(path))
    owner = await hass_client(hass_access_token)
    other = await hass_client(hass_read_only_access_token)
    anonymous = await hass_client_no_auth()
    assert (await anonymous.get(URL, headers=headers())).status == 401
    signed = async_sign_path(hass, URL, timedelta(seconds=60))
    assert (await anonymous.get(signed, headers=headers())).status == 403
    assert (await owner.get(URL, headers=headers())).status == 204
    assert (await owner.put(URL, headers=headers(), data=picture())).status == 204
    assert (await other.get(URL, headers=headers())).status == 204
    assert (await other.delete(URL, headers=headers())).status == 204
    response = await owner.get(URL, headers=headers())
    assert response.headers["Cache-Control"] == "no-store"
    assert response.content_type == "image/jpeg"
    assert response.headers["X-ChatAssistant-Opacity"] == "25"
    saved = await response.read()
    with Image.open(BytesIO(saved)) as image:
        assert image.size == (40, 20)
        assert not image.getexif()
    assert (await owner.put(URL, headers=headers(opacity=0))).status == 204
    assert (await hass.async_add_executor_job(path.stat)).st_mode & 0o077 == 0
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (await owner.get(URL, headers=headers())).status == 503
    store.data = None
    assert await hass.config_entries.async_setup(entry.entry_id)
    response = await owner.get(URL, headers=headers())
    assert response.headers["X-ChatAssistant-Opacity"] == "0"
    assert await response.read() == saved
    assert (await owner.delete(URL, headers=headers())).status == 204
    assert (await owner.get(URL, headers=headers())).status == 204
    assert (await owner.put(URL, headers=headers(), data=picture())).status == 204
    await hass.config_entries.async_remove(entry.entry_id)
    assert not await hass.async_add_executor_job(path.exists)


async def test_direct_override_inherits_and_rechecks_current_rights(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_read_only_access_token: str,
    hass_read_only_user: MockUser,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A non-admin may customize their chat but not borrow another station."""
    manager = require_runtime_data(hass).session_manager
    await _card(
        hass_ws_client, "st_a", "Synthetic A", access_token=hass_read_only_access_token
    )
    await _card(hass_ws_client, "st_b", "Synthetic B")
    await _card(
        hass_ws_client, "st_c", "Synthetic C", access_token=hass_read_only_access_token
    )
    client = await hass_client(hass_read_only_access_token)
    direct = headers("direct", "st_b", "st_a", opacity=64)
    assert (
        await client.get(URL, headers=headers("direct", "st_a", "st_b"))
    ).status == 403
    assert (
        await client.get(URL, headers=headers("direct", "unknown", "st_a"))
    ).status == 403
    assert (await client.put(URL, headers=headers(), data=picture())).status == 204
    assert (await client.get(URL, headers=direct)).headers[
        "X-ChatAssistant-Inherited"
    ] == "true"
    assert (await client.put(URL, headers=direct, data=picture("blue"))).status == 204
    response = await client.get(URL, headers=headers("direct", "st_b", "st_c"))
    assert response.headers["X-ChatAssistant-Inherited"] == "false"
    assert response.headers["X-ChatAssistant-Opacity"] == "64"
    assert (await client.delete(URL, headers=direct)).status == 204
    assert (await client.get(URL, headers=direct)).headers[
        "X-ChatAssistant-Inherited"
    ] == "true"
    assert (await client.put(URL, headers=direct, data=picture())).status == 204
    await manager.access.async_update({hass_read_only_user.id: ["messenger"]})
    assert (await client.get(URL, headers=direct)).status == 403
    assert (await client.delete(URL, headers=direct)).status == 403
    await manager.access.async_update({hass_read_only_user.id: []})
    assert (await client.get(URL, headers=headers())).status == 403


async def test_messenger_child_grants_and_account_change(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
    hass_read_only_access_token: str,
) -> None:
    """Match Telegram child whitelists and don't reuse settings across accounts."""
    hub = require_runtime_data(hass).messenger_hub
    admin = await hass_client(hass_access_token)
    child = await hass_client(hass_read_only_access_token)
    allowed = headers("messenger", "allowed", module="telegram")
    denied = headers("messenger", "denied", module="telegram")
    assert (await child.get(URL, headers=allowed)).status == 403
    module = TelegramUserModule(hass, hub, 1, "unused", "")
    module.status = STATUS_CONNECTED
    module._user_id = 123
    module.account_ids = ("123",)
    hub.modules["telegram"] = module
    assert (await child.get(URL, headers=denied)).status == 403
    assert (await child.put(URL, headers=allowed, data=picture())).status == 204
    assert (await admin.get(URL, headers=allowed)).status == 204
    assert (await admin.put(URL, headers=denied, data=picture())).status == 204
    assert (await child.get(URL, headers=allowed)).status == 200
    module._user_id = 456
    module.account_ids = ("456",)
    assert (await admin.get(URL, headers=denied)).status == 204
    assert (await child.get(URL, headers=allowed)).status == 403


async def test_archive_only_chat_requires_an_administrator_and_an_existing_chat(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
    hass_read_only_access_token: str,
) -> None:
    """An imported chat is available in the archive even without a live module."""
    archive = require_runtime_data(hass).messenger_hub.archive
    item = {
        "module": "whatsapp",
        "chat_id": "import_demo",
        "id": "one",
        "text": "Hello",
    }
    assert await archive.async_record(item) == 1
    scope = headers("messenger", "import_demo", module="whatsapp")
    admin = await hass_client(hass_access_token)
    child = await hass_client(hass_read_only_access_token)
    assert (await child.put(URL, headers=scope, data=picture())).status == 403
    assert (await admin.put(URL, headers=scope, data=picture())).status == 204
    assert (await admin.get(URL, headers=scope)).status == 200
    await archive.async_clear("whatsapp", "import_demo")
    assert (await admin.get(URL, headers=scope)).status == 403


@pytest.mark.parametrize(
    ("overrides", "data", "status"),
    [
        ({"X-ChatAssistant-Background": "kind"}, b"", 400),
        ({"X-ChatAssistant-Background": "kind=default&kind=other"}, b"", 400),
        ({"X-ChatAssistant-Background": "chat=" + 4096 * "a"}, b"", 400),
        ({"X-ChatAssistant-Opacity": "101"}, b"", 400),
        ({}, b"not a JPEG", 400),
        ({}, picture(size=(1921, 2)), 400),
        ({}, b"a" * (MAX_BYTES + 1), 413),
    ],
)
async def test_validation_preserves_previous_image(
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
    overrides: dict[str, str],
    data: bytes,
    status: int,
) -> None:
    """Invalid sizes, images and scope do not replace the stored value."""
    client = await hass_client(hass_access_token)
    assert (await client.put(URL, headers=headers(), data=picture())).status == 204
    saved = await (await client.get(URL, headers=headers())).read()
    assert (
        await client.put(URL, headers={**headers(), **overrides}, data=data)
    ).status == status
    assert await (await client.get(URL, headers=headers())).read() == saved


async def test_failed_and_concurrent_writes(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
    hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Simultaneous saves don't drop another user's setting; HA write failures surface."""
    admin = await hass_client(hass_access_token)
    other = await hass_client(hass_read_only_access_token)
    responses = await asyncio.gather(
        admin.put(URL, headers=headers(opacity=11), data=picture("red")),
        other.put(URL, headers=headers(opacity=33), data=picture("blue")),
    )
    assert [response.status for response in responses] == [204, 204]
    assert (await other.get(URL, headers=headers())).headers[
        "X-ChatAssistant-Opacity"
    ] == "33"

    async def fail_write(_data: object) -> None:
        raise WriteError("test failure")

    monkeypatch.setattr(background_store(hass).storage, "_async_write_data", fail_write)
    assert (
        await admin.put(URL, headers=headers(opacity=55), data=picture("green"))
    ).status == 503
    assert (await admin.get(URL, headers=headers())).headers[
        "X-ChatAssistant-Opacity"
    ] == "11"


@pytest.mark.parametrize("method", ["GET", "PUT"])
async def test_inflight_request_rechecks_revocation(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_read_only_access_token: str,
    hass_read_only_user: MockUser,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
) -> None:
    """Revoking access during a storage await denies the pending operation."""
    client = await hass_client(hass_read_only_access_token)
    assert (await client.put(URL, headers=headers(), data=picture())).status == 204
    store = background_store(hass)
    async_load = store.async_load
    entered = asyncio.Event()
    proceed = asyncio.Event()

    async def wait_for_access_update() -> Backgrounds:
        entered.set()
        await proceed.wait()
        return await async_load()

    monkeypatch.setattr(store, "async_load", wait_for_access_update)

    async def request() -> int:
        response = await client.request(method, URL, headers=headers(opacity=90))
        return response.status

    async with asyncio.TaskGroup() as group:
        result = group.create_task(request())
        await asyncio.wait_for(entered.wait(), timeout=5)
        await require_runtime_data(hass).session_manager.access.async_update(
            {hass_read_only_user.id: []}
        )
        proceed.set()
    assert result.result() == 403
    assert (await async_load())[hass_read_only_user.id]["default"]["opacity"] == 25


async def test_quota_and_missing_opacity_target(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
) -> None:
    """Only overrides count toward the quota; missing images cannot be adjusted."""
    hub = require_runtime_data(hass).messenger_hub
    hub.modules["telegram"] = TelegramUserModule(hass, hub, 1, "unused", "")
    admin = await hass_client(hass_access_token)
    assert (await admin.put(URL, headers=headers())).status == 400
    for i in range(MAX_OVERRIDES):
        response = await admin.put(
            URL, headers=headers("messenger", str(i), module="telegram"), data=picture()
        )
        assert response.status == 204
    overflow = headers("messenger", "overflow", module="telegram")
    assert (await admin.put(URL, headers=overflow, data=picture())).status == 409
    assert (await admin.put(URL, headers=headers(), data=picture())).status == 204


@pytest.mark.parametrize(
    ("method", "change"),
    [
        ("PUT", "revoke"),
        ("DELETE", "revoke"),
        ("DELETE", "reload"),
        ("PUT", "regrant"),
        ("DELETE", "restore_retry"),
    ],
)
async def test_denied_write_preserves_durable_image(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    disk_store: None,
    hass_client: ClientFactory,
    hass_read_only_access_token: str,
    hass_read_only_user: MockUser,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    change: str,
) -> None:
    """A change rejected during the disk write must not replace the saved image."""
    client = await hass_client(hass_read_only_access_token)
    store = background_store(hass)
    assert (await client.put(URL, headers=headers(), data=picture())).status == 204
    write = store.storage._async_write_data
    entered = asyncio.Event()
    proceed = asyncio.Event()
    writes = 0

    async def paused_write(data: dict[str, object]) -> None:
        nonlocal writes
        writes += 1
        entered.set()
        await proceed.wait()
        if change == "restore_retry" and writes == 2:
            raise WriteError("Synthetic rollback failure")
        await write(data)

    monkeypatch.setattr(store.storage, "_async_write_data", paused_write)
    async with asyncio.TaskGroup() as group:
        pending = group.create_task(
            client.request(method, URL, headers=headers(opacity=77))
        )
        try:
            await asyncio.wait_for(entered.wait(), timeout=5)
            if change == "reload":
                assert await asyncio.wait_for(
                    hass.config_entries.async_reload(entry.entry_id), timeout=10
                )
            else:
                access = require_runtime_data(hass).session_manager.access
                await access.async_update({hass_read_only_user.id: []})
                if change == "regrant":
                    await access.async_update({hass_read_only_user.id: ["chat"]})
        finally:
            proceed.set()
    if change == "restore_retry":
        assert pending.result().status == 503
        access = require_runtime_data(hass).session_manager.access
        await access.async_update({hass_read_only_user.id: ["chat"]})
        assert (await client.get(URL, headers=headers())).status == 200
    else:
        assert pending.result().status == 403
    persisted = await store.storage.async_load()
    assert persisted
    assert persisted[hass_read_only_user.id]["default"]["opacity"] == 25


async def test_missing_fingerprint_key_disables_messenger_overrides(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing local key must not collapse different chats onto one record."""
    hub = require_runtime_data(hass).messenger_hub
    monkeypatch.setattr(hub, "_cipher", UrlCipher(hass))
    module = TelegramUserModule(hass, hub, 1, "unused", "")
    module.account_ids = ("123",)
    hub.modules[module.key] = module
    client = await hass_client(hass_access_token)
    assert (await client.put(URL, headers=headers(), data=picture())).status == 204
    first = headers("messenger", "first", module=module.key)
    assert (await client.put(URL, headers=first, data=picture("blue"))).status == 403
    module.account_ids = ("456",)
    second = headers("messenger", "second", module=module.key)
    assert (await client.get(URL, headers=second)).status == 403
    assert (await client.get(URL, headers=headers())).status == 200


async def test_archived_wallpapers_do_not_exhaust_quota_after_clear(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
) -> None:
    """A deleted archive chat must free space without removing live archives."""
    archive = require_runtime_data(hass).messenger_hub.archive
    client = await hass_client(hass_access_token)
    for i in range(MAX_OVERRIDES + 1):
        chat = f"import_{i}"
        scope = headers("messenger", chat, module="whatsapp")
        assert (
            await archive.async_record(
                {"module": "whatsapp", "chat_id": chat, "id": "one"}
            )
            == 1
        )
        assert (await client.put(URL, headers=scope, data=picture())).status == 204
        if i:
            assert await archive.async_clear("whatsapp", chat) == 1
    kept = headers("messenger", "import_0", module="whatsapp")
    assert (await client.get(URL, headers=kept)).status == 200


async def test_waha_wallpaper_survives_added_lid_but_not_account_switch(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: ClientFactory,
    hass_access_token: str,
) -> None:
    """Learning an additional ID is not the same as changing accounts."""
    hub = require_runtime_data(hass).messenger_hub
    module = WahaWhatsAppModule(
        hass, hub, "https://example.invalid", "unused", "default"
    )
    hub.modules[module.key] = module
    module._note_account({"id": "100@c.us"})
    client = await hass_client(hass_access_token)
    scope = headers("messenger", "demo", module=module.key)
    assert (await client.put(URL, headers=scope, data=picture())).status == 204
    module._note_account({"id": "100@c.us", "lid": "200@lid"})
    assert (await client.get(URL, headers=scope)).status == 200
    module._note_account({"id": "101@c.us", "lid": "201@lid"})
    assert (await client.get(URL, headers=scope)).status == 204


async def test_account_switch_reclaims_old_wallpaper_quota(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    disk_store: None,
    hass_client: ClientFactory,
    hass_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Old Telegram overrides do not block a new account or evict WhatsApp."""
    hub = require_runtime_data(hass).messenger_hub
    telegram = TelegramUserModule(hass, hub, 1, "unused", "")
    whatsapp = WahaWhatsAppModule(
        hass, hub, "https://example.invalid", "unused", "default"
    )
    hub.modules.update(telegram=telegram, whatsapp=whatsapp)
    telegram.account_ids = ("123",)
    whatsapp._note_account({"id": "100@c.us"})
    client = await hass_client(hass_access_token)
    kept = headers("messenger", "kept", module="whatsapp")
    assert (await client.put(URL, headers=kept, data=picture())).status == 204
    for i in range(MAX_OVERRIDES - 1):
        scope = headers("messenger", str(i), module="telegram")
        assert (await client.put(URL, headers=scope, data=picture())).status == 204

    old = headers("messenger", "0", module="telegram")
    new = headers("messenger", "new", module="telegram")
    telegram.account_ids = ()
    assert (await client.put(URL, headers=new, data=picture("blue"))).status == 409
    telegram.account_ids = ("123",)
    assert (await client.get(URL, headers=old)).status == 200

    telegram.account_ids = ("456",)
    assert (await client.get(URL, headers=old)).status == 204
    assert (await client.delete(URL, headers=old)).status == 204
    store = background_store(hass)
    save = store.async_save

    async def switch_back_during_save(data: Backgrounds) -> bool:
        saved = await save(data)
        telegram.account_ids = ("123",)
        return saved

    with monkeypatch.context() as patch:
        patch.setattr(store, "async_save", switch_back_during_save)
        other = headers("messenger", "new", module="whatsapp")
        assert (await client.put(URL, headers=other, data=picture())).status == 503
    assert (await client.get(URL, headers=old)).status == 200

    telegram.account_ids = ("456",)
    assert (await client.put(URL, headers=new, data=picture("blue"))).status == 204
    assert (await client.get(URL, headers=kept)).status == 200
    telegram.account_ids = ("123",)
    store.data = None
    assert (await client.get(URL, headers=old)).status == 204
    assert (await client.get(URL, headers=new)).status == 204


async def test_waha_wallpaper_survives_added_primary_id(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    disk_store: None,
    hass_client: ClientFactory,
    hass_access_token: str,
) -> None:
    """A persisted LID-only wallpaper is still readable, editable and removable."""
    hub = require_runtime_data(hass).messenger_hub
    module = WahaWhatsAppModule(
        hass, hub, "https://example.invalid", "unused", "default"
    )
    hub.modules[module.key] = module
    module._note_account({"lid": "200@lid"})
    client = await hass_client(hass_access_token)
    scope = headers("messenger", "demo", module=module.key)
    assert (await client.put(URL, headers=scope, data=picture())).status == 204
    background_store(hass).data = None
    module._note_account({"id": "100@c.us", "lid": "200@lid"})
    assert (await client.get(URL, headers=scope)).status == 200
    assert (
        await client.put(URL, headers={**scope, "X-ChatAssistant-Opacity": "61"})
    ).status == 204
    module._note_account({"id": "101@c.us", "lid": "201@lid"})
    assert (await client.get(URL, headers=scope)).status == 204
    module._note_account({"id": "100@c.us", "lid": "200@lid"})
    response = await client.get(URL, headers=scope)
    assert response.headers["X-ChatAssistant-Opacity"] == "61"
    assert (await client.delete(URL, headers=scope)).status == 204
    assert (await client.get(URL, headers=scope)).status == 204


async def test_readback_failure_does_not_resurrect_deleted_image(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    disk_store: None,
    hass_client: ClientFactory,
    hass_access_token: str,
    hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A later save must reload from disk after an indeterminate save result."""
    owner = await hass_client(hass_access_token)
    other = await hass_client(hass_read_only_access_token)
    assert (await owner.put(URL, headers=headers(), data=picture())).status == 204
    storage = background_store(hass).storage

    async def failed_readback() -> Backgrounds:
        raise HomeAssistantError("Synthetic read error")

    with monkeypatch.context() as patch:
        patch.setattr(storage, "async_load", failed_readback)
        response = await owner.delete(URL, headers=headers())
        assert response.status in (500, 503)
    assert await storage.async_load() == {}
    assert (await other.put(URL, headers=headers(), data=picture("blue"))).status == 204
    assert (await owner.get(URL, headers=headers())).status == 204
    assert response.status == 503
