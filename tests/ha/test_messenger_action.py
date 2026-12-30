"""Action send_messenger_message for automations (#771)."""

from __future__ import annotations

import asyncio
from io import BytesIO
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import aiohttp
from PIL import Image
import pytest
from telethon.errors import ChatWriteForbiddenError
from test_live_privacy_v3 import _setup
from test_live_transcripts import Card

from custom_components.chatassistant import messenger_action
from custom_components.chatassistant.const import CONF_ACTION_CONTACTS
from custom_components.chatassistant.messenger import MessengerHub, discord, playstation
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
)
from custom_components.chatassistant.messenger.matrix import MatrixModule, _Room
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.http import current_request
from homeassistant.helpers.script import Script
from homeassistant.helpers.service import (
    async_get_all_descriptions,
    async_set_service_schema,
)

DOMAIN = "chatassistant"
SERVICE = "send_messenger_message"


def _image(fmt: str) -> bytes:
    with BytesIO() as data:
        Image.new("RGB", (1, 1)).save(data, fmt)
        return data.getvalue()


JPEG = _image("JPEG")


class _Mod:
    def __init__(
        self,
        key: str,
        name: str,
        chats: list[dict[str, Any]],
        *,
        media: bool = True,
        status: str = "connected",
    ) -> None:
        self.key = key
        self.account_ids = ("fixture",)
        self.name = name
        self.chats = chats
        self.status = status
        self.capabilities = frozenset({"media_send"} if media else set())
        self.sent: list[tuple[str, str, str]] = []
        self.fail: dict[str, Exception] = {}
        self.listed = 0
        self.list_error: Exception | None = None

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        self.listed += 1
        if self.list_error:
            raise self.list_error
        return [dict(c) for c in self.chats]

    def _out(self, chat_id: str, kind: str, text: str) -> dict[str, Any]:
        if chat_id in self.fail:
            raise self.fail[chat_id]
        self.sent.append((chat_id, kind, text))
        return {
            "id": f"m{len(self.sent)}",
            "chat_id": chat_id,
            "out": True,
            "text": text,
        }

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None, mentions: Any = None
    ) -> dict[str, Any]:
        return self._out(chat_id, "text", text)

    async def async_send_media(
        self, chat_id: str, media: Any, caption: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        assert media.kind == "photo" and media.data == JPEG
        return self._out(chat_id, "photo", caption)

    async def async_stop(self) -> None:
        return None


def _wa() -> _Mod:
    return _Mod(
        "whatsapp",
        "WhatsApp",
        [
            {"id": "c1", "name": "Alex Example"},
            {"id": "c2", "name": "Family Group"},
            {"id": "c3", "name": "Sam"},
            {"id": "c4", "name": "sam"},
            {"id": "import_c5", "name": "Old Chat"},
            {"id": "c6", "name": ""},
        ],
    )


async def _ready(
    hass: HomeAssistant, *mods: _Mod, **options: Any
) -> tuple[Any, list[dict[str, Any]]]:
    options.setdefault(
        CONF_ACTION_CONTACTS,
        [
            {"module": mod.key, **chat}
            for mod in mods
            for chat in mod.chats
            if messenger_action.listable(chat)
        ],
    )
    options[CONF_ACTION_CONTACTS] = await _bind(hass, options[CONF_ACTION_CONTACTS])
    entry = await _setup(hass, **options)
    hub = hass.data[DOMAIN]["messenger_hub"]
    hub.modules = {m.key: m for m in mods}
    events: list[dict[str, Any]] = []
    hub.emit = events.append
    hass.data.pop(messenger_action._SENT, None)
    return entry, events


async def _send(
    hass: HomeAssistant, context: Context | None = None, **data: Any
) -> Any:
    return await hass.services.async_call(
        DOMAIN, SERVICE, data, blocking=True, return_response=True, context=context
    )


def _camera(monkeypatch: pytest.MonkeyPatch, image: Any) -> AsyncMock:
    camera = (
        AsyncMock(side_effect=image)
        if isinstance(image, Exception)
        else AsyncMock(return_value=image)
    )
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.camera",
        SimpleNamespace(async_get_image=camera),
    )
    return camera


async def test_names_and_ids_reach_each_chat_once(hass: HomeAssistant) -> None:
    """Names compare without case, IDs win, a chat named twice gets one message."""
    wa = _wa()
    _, events = await _ready(hass, wa)
    result = await _send(
        hass,
        messenger="whatsapp",
        contact=["alex EXAMPLE", "c2", "c1"],
        message="  The washing machine is done.  ",
    )
    assert wa.sent == [
        ("c1", "text", "The washing machine is done."),
        ("c2", "text", "The washing machine is done."),
    ]
    assert result == {
        "messages": [
            {"messenger": "whatsapp", "chat_id": "c1", "message_id": "m1"},
            {"messenger": "whatsapp", "chat_id": "c2", "message_id": "m2"},
        ]
    }
    assert [e["message"]["id"] for e in events] == ["m1", "m2"]
    assert {e["type"] for e in events} == {"sent"}
    assert wa.listed == 0


async def test_only_administrators_and_automations_send(
    hass: HomeAssistant, hass_read_only_user: Any, hass_admin_user: Any
) -> None:
    wa = _wa()
    await _ready(hass, wa)
    with pytest.raises(Unauthorized):
        await _send(
            hass,
            Context(user_id=hass_read_only_user.id),
            messenger="whatsapp",
            contact="c1",
            message="Hi",
        )
    assert wa.sent == []
    await _send(
        hass,
        Context(user_id=hass_admin_user.id),
        messenger="whatsapp",
        contact="c1",
        message="Hi",
    )
    await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert len(wa.sent) == 2


@pytest.mark.parametrize(
    ("data", "key", "error"),
    [
        (
            {"contact": "c1", "message": "  "},
            "messenger_action_empty",
            ServiceValidationError,
        ),
        (
            {"messenger": "telegram", "contact": "c1"},
            "messenger_action_disabled",
            ServiceValidationError,
        ),
        ({"contact": "Nobody"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": "Old Chat"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": "import_c5"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": "!!!"}, "messenger_action_unknown", ServiceValidationError),
        (
            {"contact": ["c1", "SAM"]},
            "messenger_action_ambiguous",
            ServiceValidationError,
        ),
    ],
)
async def test_nothing_is_guessed(
    hass: HomeAssistant, data: dict[str, Any], key: str, error: type[Exception]
) -> None:
    """A wrong contact anywhere in the list stops the call before any send."""
    wa = _wa()
    await _ready(hass, wa)
    with pytest.raises(error) as caught:
        await _send(hass, **{"messenger": "whatsapp", "message": "Hi", **data})
    assert caught.value.translation_key == key
    assert wa.sent == []


async def test_offline_messenger(hass: HomeAssistant) -> None:
    wa = _wa()
    await _ready(hass, wa)
    wa.status = "connecting"
    with pytest.raises(HomeAssistantError) as caught:
        await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert caught.value.translation_key == "messenger_action_offline"
    assert wa.sent == []


async def test_camera_picture_with_caption(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    wa = _wa()
    _, events = await _ready(hass, wa)
    camera = _camera(
        monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg; q=1")
    )
    result = await _send(
        hass,
        messenger="whatsapp",
        contact="c1",
        message="Someone is at the door",
        camera_entity="camera.front",
    )
    assert camera.await_args.args[1] == "camera.front"
    assert wa.sent == [("c1", "photo", "Someone is at the door")]
    assert result["messages"][0]["message_id"] == "m1"
    assert len(events) == 1
    # A picture alone needs no text
    await _send(hass, messenger="whatsapp", contact="c1", camera_entity="camera.front")
    assert wa.sent[-1] == ("c1", "photo", "")


async def test_playstation_sends_picture_and_text_apart(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    ps = _Mod("playstation", "PlayStation", [{"id": "g1", "name": "Party"}])
    await _ready(hass, ps)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))
    result = await _send(
        hass,
        messenger="playstation",
        contact="Party",
        message="Doorbell",
        camera_entity="camera.front",
    )
    assert ps.sent == [("g1", "photo", ""), ("g1", "text", "Doorbell")]
    assert result["messages"][0]["message_id"] == "m2"
    await _send(
        hass, messenger="playstation", contact="g1", camera_entity="camera.front"
    )
    assert ps.sent[-1] == ("g1", "photo", "")


@pytest.mark.parametrize(
    ("image", "key"),
    [
        (HomeAssistantError("offline"), "messenger_action_camera"),
        (TimeoutError(), "messenger_action_camera"),
        (ConnectionError(), "messenger_action_camera"),
        (
            SimpleNamespace(content=b"\xff\xd8\xff", content_type="image/jpeg"),
            "messenger_action_picture",
        ),
        (
            SimpleNamespace(content=b"GIF89a", content_type="image/gif"),
            "messenger_action_picture",
        ),
        (
            SimpleNamespace(content=b"not png", content_type="image/png"),
            "messenger_action_picture",
        ),
        (
            SimpleNamespace(
                content=b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024),
                content_type="image/png",
            ),
            "messenger_action_picture",
        ),
    ],
)
async def test_unusable_picture_sends_nothing(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, image: Any, key: str
) -> None:
    wa = _wa()
    await _ready(hass, wa)
    _camera(monkeypatch, image)
    with pytest.raises(HomeAssistantError) as caught:
        await _send(
            hass,
            messenger="whatsapp",
            contact="c1",
            message="Hi",
            camera_entity="camera.front",
        )
    assert caught.value.translation_key == key
    assert wa.sent == []


async def test_png_snapshot_is_sent_as_png(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    wa = _wa()
    await _ready(hass, wa)
    seen: list[Any] = []

    async def media(
        chat_id: str, item: Any, caption: str, reply_to: Any = None
    ) -> dict[str, Any]:
        seen.append(item)
        return {}

    monkeypatch.setattr(wa, "async_send_media", media)
    png = _image("PNG")
    _camera(monkeypatch, SimpleNamespace(content=png, content_type="image/png"))
    result = await _send(
        hass, messenger="whatsapp", contact="c1", camera_entity="camera.front"
    )
    assert (seen[0].mime, seen[0].filename) == ("image/png", "snapshot.png")
    # A send without a message ID still counts, but shows nothing in the card
    assert result["messages"][0]["message_id"] == ""


async def test_messenger_without_pictures(hass: HomeAssistant) -> None:
    wa = _Mod("whatsapp", "WhatsApp", [{"id": "c1", "name": "Alex"}], media=False)
    await _ready(hass, wa)
    with pytest.raises(ServiceValidationError) as caught:
        await _send(
            hass, messenger="whatsapp", contact="c1", camera_entity="camera.front"
        )
    assert caught.value.translation_key == "messenger_action_no_picture"


async def test_failed_sends_continue_and_report_positions(hass: HomeAssistant) -> None:
    """A failure does not stop the others; an unclear send is never repeated."""
    wa = _wa()
    await _ready(hass, wa)
    wa.fail = {"c1": MessengerError("down"), "c3": MessengerSendUnconfirmedError("?")}
    with pytest.raises(HomeAssistantError) as caught:
        await _send(
            hass, messenger="whatsapp", contact=["c1", "c2", "c3"], message="Hi"
        )
    assert caught.value.translation_key == "messenger_action_failed"
    assert caught.value.translation_placeholders == {
        "failed": "1",
        "unclear": "3",
        "partial": "-",
        "sent": "1",
    }
    assert wa.sent == [("c2", "text", "Hi")]
    wa.fail = {"c2": TimeoutError()}
    with pytest.raises(HomeAssistantError) as caught:
        await _send(hass, messenger="whatsapp", contact="c2", message="Hi")
    assert caught.value.translation_placeholders == {
        "failed": "-",
        "unclear": "1",
        "partial": "-",
        "sent": "0",
    }


async def test_rate_limit(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    wa = _wa()
    await _ready(hass, wa)
    now = [1000.0]
    monkeypatch.setattr(messenger_action.time, "monotonic", lambda: now[0])
    for _ in range(10):
        await _send(hass, messenger="whatsapp", contact=["c1", "c2"], message="Hi")
    with pytest.raises(ServiceValidationError) as caught:
        await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert caught.value.translation_key == "messenger_action_rate_limit"
    assert len(wa.sent) == 20
    now[0] += 60
    await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert len(wa.sent) == 21


CHOSEN = [
    {"module": "whatsapp", "id": "c9", "name": "Neighbour"},
    {"module": "telegram", "id": "t1", "name": "Team"},
    {"module": "nope", "id": "x", "name": "x"},
    {"module": "whatsapp", "id": ""},
    "junk",
]


async def test_chosen_contacts_need_no_list(hass: HomeAssistant) -> None:
    """A chosen chat works by ID or name even if the list does not show it."""
    wa = _wa()
    await _ready(hass, wa, **{CONF_ACTION_CONTACTS: CHOSEN})
    await _send(hass, messenger="whatsapp", contact="c9", message="Hi")
    assert wa.listed == 0
    await _send(hass, messenger="whatsapp", contact="neighbour", message="Hi")
    assert [s[0] for s in wa.sent] == ["c9", "c9"]
    assert messenger_action.chosen_contacts({CONF_ACTION_CONTACTS: "junk"}) == []


def _isolate_descriptions(hass: HomeAssistant) -> None:
    """Avoid loading unrelated HA service YAML and optional camera/TTS packages."""
    for domain, services in hass.services.async_services().items():
        if domain != DOMAIN:
            for service in services:
                async_set_service_schema(hass, domain, service, {})


async def test_selector_lists_only_chosen_chats(hass: HomeAssistant) -> None:
    entry, _ = await _ready(hass, _wa(), **{CONF_ACTION_CONTACTS: CHOSEN})
    _isolate_descriptions(hass)
    descriptions = await async_get_all_descriptions(hass)
    fields = descriptions[DOMAIN][SERVICE]["fields"]
    assert fields["contact"]["selector"]["select"]["options"] == [
        {"value": "whatsapp:c9", "label": "Neighbour · WhatsApp (c9)"},
        {"value": "telegram:t1", "label": "Team · Telegram (t1)"},
    ]
    assert descriptions[DOMAIN][SERVICE]["response"] == {"optional": True}
    assert await hass.config_entries.async_unload(entry.entry_id)
    descriptions = await async_get_all_descriptions(hass)
    assert (
        descriptions[DOMAIN][SERVICE]["fields"]["contact"]["selector"]["select"][
            "options"
        ]
        == []
    )


async def _contacts_form(hass: HomeAssistant, entry: Any) -> Any:
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "messengers"}
    )
    return await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "action_contacts"}
    )


async def test_options_step_chooses_chats(hass: HomeAssistant) -> None:
    wa = _wa()
    offline = _Mod(
        "telegram", "Telegram", [{"id": "t2", "name": "Hidden"}], status="stopped"
    )
    broken = _Mod("signal", "Signal", [])
    broken.list_error = MessengerError("down")
    other = _Mod("whatsapp_extra", "Other", [{"id": "o1", "name": "Other"}])
    entry, _ = await _ready(
        hass,
        wa,
        offline,
        broken,
        other,
        **{CONF_ACTION_CONTACTS: [{"module": "telegram", "id": "t1", "name": "Team"}]},
    )
    form = await _contacts_form(hass, entry)
    assert form["type"] is FlowResultType.FORM and form["step_id"] == "action_contacts"
    schema = form["data_schema"].schema
    field = next(k for k in schema if str(k) == "contacts")
    options = schema[field].config["options"]
    assert [o["value"] for o in options] == [
        "telegram:t1",
        "whatsapp:c1",
        "whatsapp:c2",
        "whatsapp:c3",
        "whatsapp:c4",
    ]
    assert field.default() == ["telegram:t1"]
    wa.list_error = TimeoutError()
    saved = await hass.config_entries.options.async_configure(
        form["flow_id"], {"contacts": ["whatsapp:c2"]}
    )
    await hass.async_block_till_done()
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_ACTION_CONTACTS] == [
        {
            "module": "whatsapp",
            "id": "c2",
            "name": "Family Group",
            "account": entry.runtime_data.messenger_hub.action_account(wa),
        }
    ]


async def test_options_step_without_chats(hass: HomeAssistant) -> None:
    entry, _ = await _ready(hass)
    result = await _contacts_form(hass, entry)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_action_contacts"


@pytest.mark.parametrize("contact", ["c2", "Family Group"])
@pytest.mark.parametrize("chosen", [[], [{"module": "whatsapp", "id": "c1"}]])
async def test_only_approved_chats(hass, monkeypatch, contact, chosen):
    wa = _wa()
    await _ready(hass, wa, action_contacts=chosen)
    camera = _camera(
        monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg")
    )
    with pytest.raises(ServiceValidationError):
        await _send(
            hass, messenger=wa.key, contact=contact, camera_entity="camera.front"
        )
    camera.assert_not_called()
    assert not wa.sent


async def test_ambiguity_beyond_listing_limit(hass):
    chats = [{"id": str(i), "name": str(i % 200)} for i in range(201)]
    chats[0]["name"] = chats[-1]["name"] = "Shared"
    dc = _Mod("discord", "Discord", chats[:200])
    await _ready(hass, dc, action_contacts=[{"module": dc.key, **c} for c in chats])
    with pytest.raises(ServiceValidationError) as err:
        await _send(hass, messenger=dc.key, contact="Shared", message="test")
    assert err.value.translation_key == "messenger_action_ambiguous"
    assert not dc.listed


async def test_discord_parts(hass):
    ids = [str(i) for i in range(7)]
    dc = _Mod("discord", "Discord", [{"id": i, "name": i} for i in ids])
    await _ready(hass, dc)
    with pytest.raises(ServiceValidationError):
        await _send(hass, messenger=dc.key, contact=ids, message="a" * 4096)
    assert not dc.sent
    await _send(hass, messenger=dc.key, contact=ids[0], message="a" * 4096)
    assert [len(text) for _, _, text in dc.sent] == [2000, 2000, 96]


async def test_discord_caption(hass, monkeypatch):
    dc = _Mod("discord", "Discord", [{"id": "c", "name": "Chat"}])
    await _ready(hass, dc)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))
    with pytest.raises(ServiceValidationError) as err:
        await _send(
            hass,
            messenger=dc.key,
            contact="c",
            message="a" * 2001,
            camera_entity="camera.front",
        )
    assert err.value.translation_key == "messenger_action_caption"
    assert not dc.sent


async def test_telegram_rpc_error(hass):
    tg = _Mod("telegram", "Telegram", _wa().chats)
    tg.fail["c2"] = ChatWriteForbiddenError(None)
    await _ready(hass, tg)
    with pytest.raises(HomeAssistantError) as err:
        await _send(hass, messenger=tg.key, contact=["c1", "c2", "c3"], message="test")
    assert err.value.translation_placeholders["failed"] == "2"
    assert [chat for chat, _, _ in tg.sent] == ["c1", "c3"]


async def test_missing_camera_module(hass, monkeypatch):
    await _ready(hass, _wa())
    monkeypatch.setitem(sys.modules, "homeassistant.components.camera", None)
    with pytest.raises(HomeAssistantError) as err:
        await _send(
            hass, messenger="whatsapp", contact="c1", camera_entity="camera.front"
        )
    assert err.value.translation_key == "messenger_action_camera"


async def test_contact_error_privacy(hass, caplog):
    wa = _wa()
    marker = "https://private.example.invalid/marker"
    wa.chats[0]["name"] = marker
    wa.fail["c1"] = MessengerError("offline")
    await _ready(hass, wa)
    for contact in ["c1", marker + "/unknown"]:
        seq = cv.SCRIPT_SCHEMA(
            [
                {
                    "action": DOMAIN + "." + SERVICE,
                    "data": {
                        "messenger": wa.key,
                        "contact": contact,
                        "message": "test",
                    },
                }
            ]
        )
        with pytest.raises(HomeAssistantError) as err:
            await Script(hass, seq, "synthetic", "script").async_run({}, Context())
        assert marker not in str(err.value.translation_placeholders)
    assert marker not in caplog.text


async def _bind(hass, contacts):
    """Model grants previously saved for the synthetic account."""
    hub = MessengerHub(hass)
    await hub._cipher.async_load()
    return [
        {
            **chat,
            "account": hub.action_account(
                SimpleNamespace(key=chat["module"], account_ids=("fixture",))
            ),
        }
        if isinstance(chat, dict)
        else chat
        for chat in contacts
    ]


async def _approved(hass, module, *ids):
    contacts = [{"module": module, "id": i, "name": "name" + i} for i in ids]
    return await _setup(hass, action_contacts=await _bind(hass, contacts))


async def test_ps_partial(hass, monkeypatch):
    ps = _Mod("playstation", "PlayStation", [{"id": "x", "name": "X"}])
    await _ready(hass, ps)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))
    ps.async_send_text = AsyncMock(side_effect=MessengerError("rejected"))
    with pytest.raises(HomeAssistantError) as err:
        await _send(
            hass,
            messenger=ps.key,
            contact="x",
            message="body",
            camera_entity="camera.synthetic",
        )
    assert ps.sent == [("x", "photo", "")]
    assert err.value.translation_placeholders == {
        "sent": "0",
        "failed": "-",
        "partial": "1",
        "unclear": "-",
    }


async def test_parallel_slow_batch(hass, monkeypatch):
    ids = [f"id{i}" for i in range(20)]
    wa = _Mod("whatsapp", "WhatsApp", [{"id": i, "name": i} for i in ids])
    await _ready(hass, wa)
    clock = [0]
    monkeypatch.setattr(
        messenger_action, "time", SimpleNamespace(monotonic=lambda: clock[0])
    )
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def send(cid, *args):
        calls.append(clock[0])
        if len(calls) <= 2:
            clock[0] += 21
        if len(calls) == 3:
            started.set()
            await release.wait()
        return {"id": str(len(calls))}

    wa.async_send_text = send
    batch = {"messenger": wa.key, "contact": ids, "message": "hi"}
    task = asyncio.create_task(_send(hass, **batch))
    await asyncio.wait_for(started.wait(), 5)
    with pytest.raises(ServiceValidationError):
        await _send(hass, **batch)
    clock[0] = 61
    with pytest.raises(ServiceValidationError):
        await _send(hass, **batch)
    release.set()
    await task
    assert calls.count(61) == 17


@pytest.mark.parametrize("status", [504, 200])
async def test_waha_unconfirmed(hass, status, monkeypatch, aioclient_mock):
    entry = await _approved(hass, "whatsapp", "c1")
    hub = entry.runtime_data.messenger_hub
    url = "https://waha.example.invalid"
    wa = WahaWhatsAppModule(hass, hub, url, "dummy", "dummy")
    hub.modules[wa.key] = wa
    wa.account_ids = ("fixture",)
    wa.status = "connected"
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))
    aioclient_mock.post(
        url + "/api/sendImage", status=status, text="<html>login</html>"
    )
    with pytest.raises(HomeAssistantError) as exc:
        await _send(
            hass, messenger=wa.key, contact="c1", camera_entity="camera.synthetic"
        )
    assert exc.value.translation_placeholders["unclear"] == "1"


async def test_setup_retry(hass, hass_ws_client, hass_read_only_access_token):
    entry = await _approved(hass, "whatsapp", "c1")
    with patch.object(
        entry.runtime_data.messenger_hub.stats,
        "async_load",
        side_effect=HomeAssistantError("disk"),
    ):
        assert not await hass.config_entries.async_reload(entry.entry_id)
    _isolate_descriptions(hass)
    fields = (await async_get_all_descriptions(hass))[DOMAIN][SERVICE]["fields"]
    assert fields["contact"]["selector"]["select"]["options"] == []
    await hass.config_entries.async_remove(entry.entry_id)
    guest = Card(await hass_ws_client(hass, hass_read_only_access_token), "guest")
    services = await guest.cmd("get_services")
    fields = services["result"][DOMAIN][SERVICE]["fields"]
    assert fields["contact"]["selector"]["select"]["options"] == []


async def _matrix(hass):
    entry = await _approved(hass, "matrix", "!a:example.invalid")
    hub = entry.runtime_data.messenger_hub
    mod = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "https://example.invalid",
            "access_token": "dummy",
            "user_id": "fixture",
        },
    )
    mod.status = "connected"
    hub.modules[mod.key] = mod
    mod._rooms["!a:example.invalid"] = _Room()
    return entry, mod


async def test_matrix_uncertain_action_is_not_replayed(hass):
    _, mod = await _matrix(hass)
    mod._client.request = AsyncMock(side_effect=MessengerSendUnconfirmedError())
    with pytest.raises(HomeAssistantError) as err:
        await _send(
            hass, messenger=mod.key, contact="!a:example.invalid", message="test"
        )
    assert err.value.translation_placeholders["unclear"] == "1"
    mod._client.request.assert_awaited_once()


@pytest.mark.parametrize("revoke", [False, True])
async def test_matrix_unload(hass, monkeypatch, revoke):
    entry, mod = await _matrix(hass)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))
    started, release = asyncio.Event(), asyncio.Event()
    steps = []

    async def request(method, path, **kwargs):
        steps.append((method, mod.status))
        if method == "GET":
            return {"m.upload.size": 999999}
        if method == "POST":
            started.set()
            await release.wait()
            return {"content_uri": "mxc://example.invalid/x"}
        return {"event_id": "$dummy"}

    mod._client.request = request
    task = asyncio.create_task(
        _send(
            hass,
            messenger=mod.key,
            contact="!a:example.invalid",
            camera_entity="camera.synthetic",
        )
    )
    await asyncio.wait_for(started.wait(), 5)
    if revoke:
        unloading, finish = asyncio.Event(), asyncio.Event()

        async def platforms(*args):
            unloading.set()
            await finish.wait()
            return True

        with patch.object(hass.config_entries, "async_unload_platforms", platforms):
            hass.config_entries.async_update_entry(
                entry, options={CONF_ACTION_CONTACTS: []}
            )
            try:
                await asyncio.wait_for(unloading.wait(), 5)
                release.set()
                with pytest.raises(HomeAssistantError):
                    await asyncio.wait_for(task, 5)
            finally:
                finish.set()
                await hass.async_block_till_done()
    else:
        assert await hass.config_entries.async_unload(entry.entry_id)
        release.set()
        with pytest.raises((asyncio.CancelledError, HomeAssistantError)):
            await task
    assert all(method != "PUT" for method, _ in steps)


@pytest.mark.parametrize("state", ["invite", "encrypted", "pending"])
async def test_matrix_unavailable(hass, state):
    _, mod = await _matrix(hass)
    room = mod._rooms["!a:example.invalid"]
    room.invite = state == "invite"
    room.encrypted = None if state == "pending" else state == "encrypted"
    room.name = "NewRoom"
    mod._client.request = AsyncMock()
    assert not await messenger_action.async_list_chats(mod)
    mod._client.request.reset_mock()
    with pytest.raises(ServiceValidationError):
        await _send(hass, messenger=mod.key, contact="!a:example.invalid", message="hi")
    mod._client.request.assert_not_called()


async def test_wa_alias(hass):
    lid, pn = "123456@lid", "789012@c.us"
    entry = await _approved(hass, "whatsapp", lid, pn)
    hub = entry.runtime_data.messenger_hub
    wa = WahaWhatsAppModule(hass, hub, "https://waha.example.invalid", "dummy", "dummy")
    hub.modules[wa.key] = wa
    wa.account_ids = ("fixture",)
    wa.status = "connected"
    wa._phones[lid] = pn
    assert pn in wa._same_chat(lid)
    out = []

    async def req(method, path, **kwargs):
        if method == "GET":
            return [{"id": pn, "name": "NewName"}]
        out.append(kwargs["json_body"]["chatId"])
        return {}

    wa._client.request = req
    await _send(hass, messenger=wa.key, contact=[lid, pn], message="hi")
    assert out == [lid]


async def test_options_reload(hass):
    wa = _wa()
    entry, _ = await _ready(hass, wa)
    started, release = asyncio.Event(), asyncio.Event()

    async def slow(limit):
        started.set()
        await release.wait()
        return []

    wa.async_list_chats = slow
    task = asyncio.create_task(_contacts_form(hass, entry))
    await asyncio.wait_for(started.wait(), 5)
    assert await hass.config_entries.async_reload(entry.entry_id)
    release.set()
    assert (await task)["type"] is FlowResultType.ABORT


async def test_module_removed_between_parts(hass, monkeypatch):
    ps = _Mod("playstation", "PlayStation", [{"id": "x", "name": "Party"}])
    entry, _ = await _ready(hass, ps)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))

    async def photo(*args):
        entry.runtime_data.messenger_hub.modules.pop(ps.key)
        return {"id": "picture"}

    monkeypatch.setattr(ps, "async_send_media", photo)
    with pytest.raises(HomeAssistantError) as err:
        await _send(
            hass,
            messenger=ps.key,
            contact="x",
            message="test",
            camera_entity="camera.front",
        )
    assert not ps.sent
    assert err.value.translation_placeholders["partial"] == "1"
    assert hass.data[messenger_action._SENT].pending == 0


async def test_action_in_script_reaches_subscribed_card(hass, hass_ws_client):
    """Use a real options save, service descriptions, script and card subscription."""
    entry = await _setup(hass)
    wa = _wa()
    entry.runtime_data.messenger_hub.modules[wa.key] = wa
    with pytest.raises(ServiceValidationError):
        await _send(hass, messenger=wa.key, contact="c2", message="test")
    form = await _contacts_form(hass, entry)
    await hass.config_entries.options.async_configure(
        form["flow_id"], {"contacts": ["whatsapp:c2"]}
    )
    await hass.async_block_till_done()
    entry.runtime_data.messenger_hub.modules[wa.key] = wa
    _isolate_descriptions(hass)
    fields = (await async_get_all_descriptions(hass))[DOMAIN][SERVICE]["fields"]
    selector = fields["contact"]["selector"]["select"]
    assert selector["multiple"] and selector["custom_value"]
    (choice,) = selector["options"]
    assert choice["value"] == "whatsapp:c2"
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "chatassistant/messenger/subscribe"})
    assert (await ws.receive_json())["success"]
    seq = cv.SCRIPT_SCHEMA(
        [
            {
                "action": DOMAIN + "." + SERVICE,
                "data": {
                    "messenger": wa.key,
                    "contact": [choice["value"], "c2"],
                    "message": "Test {{ 1 + 1 }}",
                },
            }
        ]
    )
    await Script(hass, seq, "synthetic", "script").async_run({}, Context())
    event = (await asyncio.wait_for(ws.receive_json(), 3))["event"]
    assert event["type"] == "sent" and event["module"] == wa.key
    assert event["message"]["chat_id"] == "c2"
    assert event["message"]["text"] == "Test 2"
    assert wa.sent == [("c2", "text", "Test 2")]
    await ws.close()

    form = await _contacts_form(hass, entry)
    await hass.config_entries.options.async_configure(form["flow_id"], {"contacts": []})
    await hass.async_block_till_done()
    assert entry.options[CONF_ACTION_CONTACTS] == []
    fields = (await async_get_all_descriptions(hass))[DOMAIN][SERVICE]["fields"]
    assert not fields["contact"]["selector"]["select"]["options"]
    await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await _send(hass, messenger=wa.key, contact="c2", message="test")
    assert err.value.translation_key == "not_loaded"


async def test_selector_is_bound_to_messenger_and_id(hass):
    """Do not reinterpret another account's ID or a removed choice as a name."""
    wa = _wa()
    wa.chats.append({"id": "c7", "name": "whatsapp:gone"})
    tg = _Mod("telegram", "Telegram", [{"id": "c2", "name": "Other"}])
    await _ready(hass, wa, tg)
    for wrong in ("telegram:c2", "whatsapp:gone"):
        with pytest.raises(ServiceValidationError):
            await _send(hass, messenger=wa.key, contact=["c1", wrong], message="Hi")
    assert not wa.sent and not tg.sent
    await _send(hass, messenger=wa.key, contact="whatsapp:c3", message="Hi")
    assert wa.sent == [("c3", "text", "Hi")]


async def test_options_admin_only(hass, hass_read_only_user):
    wa = _wa()
    entry, _ = await _ready(hass, wa, action_contacts=[])
    form = await _contacts_form(hass, entry)
    token = current_request.set({KEY_HASS_USER: hass_read_only_user})
    try:
        assert (await _contacts_form(hass, entry))[
            "reason"
        ] == "action_contacts_admin_only"
        result = await hass.config_entries.options.async_configure(
            form["flow_id"], {"contacts": ["whatsapp:c1"]}
        )
        assert result["reason"] == "action_contacts_admin_only"
    finally:
        current_request.reset(token)
    assert wa.listed == 1
    assert not entry.options[CONF_ACTION_CONTACTS]


async def test_stale_options_cannot_restore_revoked_contacts(hass):
    tg = _Mod("telegram", "Telegram", [])
    tg.list_error = ChatWriteForbiddenError(None)
    entry, _ = await _ready(hass, _wa(), tg)
    form = await _contacts_form(hass, entry)
    assert form["type"] == FlowResultType.FORM
    hass.config_entries.async_update_entry(entry, options={CONF_ACTION_CONTACTS: []})
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {"contacts": ["whatsapp:c1"]}
    )
    assert result["reason"] == "action_contacts_changed"
    assert not entry.options[CONF_ACTION_CONTACTS]


async def test_caller_cancellation_releases_unattempted_slots(hass):
    wa = _wa()
    entry, _ = await _ready(hass, wa)
    started = asyncio.Event()

    async def blocked(*args):
        started.set()
        await asyncio.Event().wait()

    wa.async_send_text = blocked
    task = asyncio.create_task(
        _send(hass, messenger=wa.key, contact=["c1", "c2"], message="test")
    )
    await asyncio.wait_for(started.wait(), 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not entry.runtime_data.messenger_hub.action_tasks
    limit = hass.data[messenger_action._SENT]
    assert len(limit.sent) == 1 and not limit.pending


@pytest.mark.parametrize(
    ("key", "query", "name"),
    [
        ("whatsapp", "Team 🏢", "Team 🏠"),
        ("whatsapp", "Room-A", "Room A"),
        ("telegram", "-123", "123"),
        ("telegram", "-123", "-123"),
        ("discord", "123", "123"),
        ("matrix", "!gone:example.invalid", "!gone:example.invalid"),
        ("signal", "g:abcd", "g:abcd"),
        ("whatsapp", "123@lid", "123@lid"),
        ("playstation", "~gone", "~gone"),
    ],
)
async def test_never_guess_a_similar_name_or_removed_id(hass, key, query, name):
    mod = _Mod(key, key, [{"id": "other", "name": name}])
    await _ready(hass, mod)
    with pytest.raises(ServiceValidationError) as err:
        await _send(hass, messenger=key, contact=["other", query], message="test")
    assert err.value.translation_key == "messenger_action_unknown"
    assert not mod.sent


async def test_service_event_and_background_failure_are_private(
    hass, hass_read_only_user, caplog, monkeypatch
):
    wa = _wa()
    await _ready(hass, wa)
    events = []
    hass.bus.async_listen("call_service", lambda event: events.append(event.data))
    private = {
        "messenger": wa.key,
        "message": "synthetic-message-marker",
        "contact": "synthetic-contact-marker",
        "camera_entity": "camera.synthetic_marker",
    }
    with pytest.raises(Unauthorized):
        await _send(hass, Context(user_id=hass_read_only_user.id), **private)
    await hass.services.async_call(DOMAIN, SERVICE, dict(private), blocking=False)
    await hass.async_block_till_done()
    _camera(monkeypatch, HomeAssistantError("offline"))
    await hass.services.async_call(
        DOMAIN, SERVICE, {**private, "contact": "c1"}, blocking=False
    )
    await hass.async_block_till_done()
    calls = [e["service_data"] for e in events if e["service"] == SERVICE]
    assert calls == [{"messenger": wa.key}] * 3
    assert "Error executing service" in caplog.text
    for field in ("message", "contact", "camera_entity"):
        assert private[field] not in caplog.text
    assert not wa.sent


@pytest.mark.parametrize("lid_first", [False, True])
@pytest.mark.parametrize("timestamp", [None, 1])
async def test_wa_alias_learned_from_first_response(hass, lid_first, timestamp):
    lid, pn = "123456@lid", "789012@c.us"
    entry = await _approved(hass, "whatsapp", pn, lid)
    hub = entry.runtime_data.messenger_hub
    wa = WahaWhatsAppModule(hass, hub, "https://waha.example.invalid", "dummy", "dummy")
    hub.modules[wa.key] = wa
    wa.account_ids = ("fixture",)
    wa.status = "connected"
    first, second = (lid, pn) if lid_first else (pn, lid)
    receipt = {"id": f"true_{second}_x"}
    if timestamp:
        receipt["timestamp"] = timestamp
    wa._client.request = AsyncMock(return_value=receipt)
    result = await _send(
        hass, messenger=wa.key, contact=[first, second], message="test"
    )
    wa._client.request.assert_awaited_once()
    assert [m["chat_id"] for m in result["messages"]] == [first]
    limit = hass.data[messenger_action._SENT]
    assert len(limit.sent) == 1 and not limit.pending


async def test_waha_login_page_does_not_prevent_revocation(hass, aioclient_mock):
    entry = await _approved(hass, "whatsapp", "c1")
    hub = entry.runtime_data.messenger_hub
    url = "https://waha.example.invalid"
    wa = WahaWhatsAppModule(hass, hub, url, "dummy", "dummy")
    wa.status = "connected"
    wa.account_ids = ("fixture",)
    hub.modules[wa.key] = wa
    hub.modules["signal"] = _Mod("signal", "Signal", [{"id": "s1", "name": "Other"}])
    aioclient_mock.get(url + "/api/dummy/chats/overview", text="<html>login</html>")
    form = await _contacts_form(hass, entry)
    schema = form["data_schema"].schema
    field = next(k for k in schema if str(k) == "contacts")
    assert field.default() == ["whatsapp:c1"]
    assert {o["value"] for o in schema[field].config["options"]} == {
        "whatsapp:c1",
        "signal:s1",
    }
    await hass.config_entries.options.async_configure(form["flow_id"], {"contacts": []})
    await hass.async_block_till_done()
    assert not entry.options[CONF_ACTION_CONTACTS]


@pytest.mark.parametrize(
    "failure", ["disconnect", "empty", "html", "gateway", "malformed"]
)
async def test_discord_unconfirmed_continues_batch(hass, aioclient_mock, failure):
    first, second = "700000000000000001", "700000000000000002"
    entry = await _approved(hass, "discord", first, second)
    hub = entry.runtime_data.messenger_hub
    mod = discord.DiscordModule(hass, hub, {"token": "dummy", "bot_id": "fixture"})
    hub.modules[mod.key] = mod
    mod.status = "connected"
    for cid in (first, second):
        mod._add_channel({"id": cid, "type": 0, "name": "Channel"})
    url = f"{discord.API}/channels/{first}/messages"
    if failure == "disconnect":
        aioclient_mock.post(url, exc=aiohttp.ServerDisconnectedError())
    elif failure == "html":
        aioclient_mock.post(url, text="<html>login</html>")
    elif failure == "malformed":
        aioclient_mock.post(
            url,
            json={"id": "1300000000000000098", "channel_id": first, "author": "bot"},
        )
    else:
        aioclient_mock.post(url, status=204 if failure == "empty" else 504)
    aioclient_mock.post(
        f"{discord.API}/channels/{second}/messages",
        json={"id": "1300000000000000099", "channel_id": second, "content": "test"},
    )
    with pytest.raises(HomeAssistantError) as err:
        await _send(hass, messenger=mod.key, contact=[first, second], message="test")
    assert err.value.translation_placeholders == {
        "failed": "-",
        "unclear": "1",
        "partial": "-",
        "sent": "1",
    }
    assert aioclient_mock.call_count == 2
    assert mod._channels[first].last is None


@pytest.mark.parametrize("photo", [True, False])
async def test_telegram_revoke_during_lookup(hass, monkeypatch, photo):
    entry = await _approved(hass, "telegram", "-123")
    hub = entry.runtime_data.messenger_hub
    mod = TelegramUserModule(hass, hub, 1, "dummy", "dummy")
    hub.modules[mod.key] = mod
    mod.status = "connected"
    mod.account_ids = ("fixture",)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))

    async def resolve(peer):
        hass.config_entries.async_update_entry(
            entry, options={CONF_ACTION_CONTACTS: []}
        )
        return peer

    send = AsyncMock(side_effect=HomeAssistantError("unexpected send"))
    mod._client = SimpleNamespace(
        get_input_entity=resolve,
        send_message=send,
        send_file=send,
        disconnect=AsyncMock(),
    )
    fields = {"camera_entity": "camera.synthetic"} if photo else {"message": "test"}
    with pytest.raises(HomeAssistantError) as err:
        await _send(hass, messenger=mod.key, contact="-123", **fields)
    await hass.async_block_till_done()
    assert err.value.translation_key == "messenger_action_failed"
    send.assert_not_awaited()


@pytest.mark.parametrize("stage", ["GET", "POST"])
async def test_matrix_revoked_before_unload_starts(hass, monkeypatch, stage):
    """The revoked options are visible before HA has even started the reload."""
    room = "!a:example.invalid"
    entry, mod = await _matrix(hass)
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))
    methods = []

    async def request(method, path, **kwargs):
        methods.append(method)
        if method == stage:
            hass.config_entries.async_update_entry(
                entry, options={CONF_ACTION_CONTACTS: []}
            )
        if method == "GET":
            return {"m.upload.size": 999999}
        return {"content_uri": "mxc://example.invalid/x"}

    mod._client.request = request
    with pytest.raises(HomeAssistantError) as err:
        await _send(
            hass, messenger=mod.key, contact=room, camera_entity="camera.synthetic"
        )
    await hass.async_block_till_done()
    assert err.value.translation_key == "messenger_action_failed"
    assert methods == (["GET"] if stage == "GET" else ["GET", "POST"])


async def test_unload_stops_batch_before_platforms_finish(hass):
    wa = _wa()
    entry, _ = await _ready(hass, wa)
    started, release = asyncio.Event(), asyncio.Event()
    unloading, finish = asyncio.Event(), asyncio.Event()
    calls = []

    async def send(cid, *args):
        calls.append(cid)
        started.set()
        await release.wait()
        return {"id": "test"}

    async def platforms(*args):
        unloading.set()
        await finish.wait()
        return True

    wa.async_send_text = send
    task = asyncio.create_task(
        _send(hass, messenger=wa.key, contact=["c1", "c2"], message="test")
    )
    await asyncio.wait_for(started.wait(), 5)
    with patch.object(hass.config_entries, "async_unload_platforms", platforms):
        unload = asyncio.create_task(hass.config_entries.async_unload(entry.entry_id))
        try:
            await asyncio.wait_for(unloading.wait(), 5)
            release.set()
            with pytest.raises(HomeAssistantError):
                await asyncio.wait_for(task, 5)
            assert calls == ["c1"]
        finally:
            finish.set()
            await unload


async def test_whatsapp_change_rejects_stale_form_and_saved_approval(hass):
    entry = await _setup(hass)
    hub = entry.runtime_data.messenger_hub

    def account(hub, identity):
        wa = WahaWhatsAppModule(
            hass, hub, "https://waha.example.invalid", "dummy", "dummy"
        )
        hub.modules[wa.key] = wa
        wa._note_account({"id": identity})
        wa.status = "connected"
        wa._client.request = AsyncMock(return_value=[{"id": "c1", "name": "Shared"}])
        return wa

    wa = account(hub, "fixture-a")
    form = await _contacts_form(hass, entry)
    wa._note_account({"id": "fixture-b"})
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {"contacts": ["whatsapp:c1"]}
    )
    assert result["reason"] == "action_contacts_changed"
    assert not entry.options.get(CONF_ACTION_CONTACTS)
    form = await _contacts_form(hass, entry)
    await hass.config_entries.options.async_configure(
        form["flow_id"], {"contacts": ["whatsapp:c1"]}
    )
    await hass.async_block_till_done()
    assert "fixture-b" not in repr(entry.options[CONF_ACTION_CONTACTS])

    wa = account(entry.runtime_data.messenger_hub, "fixture-b")
    wa._client.request.return_value = {}
    await _send(hass, messenger=wa.key, contact="c1", message="test")
    wa._client.request.assert_awaited_once()
    wa._note_account({"id": "fixture-c"})
    with pytest.raises(ServiceValidationError):
        await _send(hass, messenger=wa.key, contact="c1", message="test")
    wa._client.request.assert_awaited_once()
    assert await hass.config_entries.async_reload(entry.entry_id)
    wa = account(entry.runtime_data.messenger_hub, "fixture-c")
    with pytest.raises(ServiceValidationError):
        await _send(hass, messenger=wa.key, contact="c1", message="test")
    wa._client.request.assert_not_awaited()
    form = await _contacts_form(hass, entry)
    field = next(k for k in form["data_schema"].schema if str(k) == "contacts")
    assert field.default() == []


async def test_missing_account_never_grants_access(hass):
    entry = await _setup(hass, action_contacts=[{"module": "whatsapp", "id": "c1"}])
    wa = _wa()
    entry.runtime_data.messenger_hub.modules[wa.key] = wa
    for ids in [(), ("fixture",)]:
        wa.account_ids = ids
        with pytest.raises(ServiceValidationError):
            await _send(hass, messenger=wa.key, contact="c1", message="test")
    assert not wa.sent


async def test_playstation_revoked_during_upload(hass, monkeypatch):
    entry = await _approved(hass, "playstation", "dm")
    hub = entry.runtime_data.messenger_hub
    mod = playstation.PlayStationModule(
        hass,
        hub,
        {
            "account": "fixture",
            "access": "dummy",
            "refresh": "dummy",
            "expires": float("inf"),
        },
    )
    hub.modules[mod.key] = mod
    mod.status = "connected"
    mod._chats["dm"] = {}
    _camera(monkeypatch, SimpleNamespace(content=JPEG, content_type="image/jpeg"))

    async def upload(*args, **kwargs):
        assert kwargs["upload"] == JPEG
        hass.config_entries.async_update_entry(
            entry, options={CONF_ACTION_CONTACTS: []}
        )
        return {"resourceId": "pic"}

    mod._client._request = AsyncMock(side_effect=upload)
    with pytest.raises(HomeAssistantError) as err:
        await _send(
            hass, messenger=mod.key, contact="dm", camera_entity="camera.synthetic"
        )
    await hass.async_block_till_done()
    assert err.value.translation_key == "messenger_action_failed"
    mod._client._request.assert_awaited_once()
