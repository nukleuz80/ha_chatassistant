"""Profile pictures of WhatsApp chats: addresses, limits, cache and pacing."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from itertools import pairwise
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.chatassistant.messenger import (
    whatsapp_avatars as avatars_module,
    whatsapp_waha,
)
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessengerError,
)
from custom_components.chatassistant.messenger.whatsapp_avatars import (
    AVATAR_GAP_SECONDS,
    AVATAR_MAX_BYTES,
    AVATAR_MISS_SECONDS,
    AVATAR_PAUSE_SECONDS,
    WhatsAppAvatars,
    allowed_url,
    image_type,
)
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule

PERSON = "15550000001@c.us"
GROUP = "120363000000000001@g.us"
PICTURE = "https://pps.whatsapp.net/v/t61/one.jpg?oh=a%2Fb&oe=1"
JPEG = b"\xff\xd8\xff\xe0picture"


class _Response:
    """An aiohttp response whose body arrives in small chunks."""

    def __init__(self, body: bytes = JPEG, status: int = 200) -> None:
        self.status = status
        self.body = body
        self.content = self
        self.sent = 0

    async def iter_chunked(self, size: int) -> AsyncIterator[bytes]:
        for start in range(0, len(self.body), min(size, 65536)):
            chunk = self.body[start : start + min(size, 65536)]
            self.sent += len(chunk)
            yield chunk

    async def text(self) -> str:
        return self.body.decode()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.fixture
def web() -> Iterator[MagicMock]:
    """Stand in for the Home Assistant web session."""
    session = MagicMock()
    session.get.side_effect = lambda *args, **kwargs: _Response()
    with patch.object(avatars_module, "async_get_clientsession", return_value=session):
        yield session


@pytest.fixture
def clock() -> Iterator[MagicMock]:
    """A clock that only moves when the code sleeps or a test sets it."""
    now = MagicMock(return_value=1000.0)

    async def sleep(seconds: float) -> None:
        now.return_value += seconds

    with (
        patch.object(avatars_module, "monotonic", now),
        patch.object(avatars_module.asyncio, "sleep", sleep),
    ):
        yield now


def _make(renew: Any = None) -> tuple[WhatsAppAvatars, AsyncMock]:
    renew_mock = AsyncMock(return_value=renew)
    return WhatsAppAvatars(MagicMock(), renew_mock), renew_mock


def _remember(avatars: WhatsAppAvatars, chat_id: str, url: Any) -> str:
    """Store an address the way an up-to-date chat list does."""
    return avatars.remember(chat_id, url, avatars.start_list())


@pytest.mark.parametrize(
    "url",
    [
        None,
        5,
        "",
        "http://pps.whatsapp.net/a.jpg",
        "https://pps.whatsapp.net:8443/a.jpg",
        "https://pps.whatsapp.net:bad/a.jpg",
        "https://user:pw@pps.whatsapp.net/a.jpg",
        "https://user@pps.whatsapp.net/a.jpg",
        "https://pps.whatsapp.net.example.org/a.jpg",
        "https://examplewhatsapp.net/a.jpg",
        "https://example.org\\.whatsapp.net/a.jpg",
        "https://192.0.2.1/a.jpg",
        "https://b\u00fccher\ud800.whatsapp.net/a.jpg",
        "https://xn--\u00fc.whatsapp.net/a.jpg",
        "https://xn--a\u0080.whatsapp.net/a.jpg",
        "https://xn--99999999.whatsapp.net/a.jpg",
        "https://pps.whatsapp.net/\ud800.jpg",
        "https://pps.whatsapp.net/a\nb.jpg",
        "/a.jpg",
    ],
)
def test_only_https_pictures_of_whatsapp_are_allowed(url: Any) -> None:
    """Any other address leaves the initials and is never requested."""
    assert allowed_url(url) is None
    assert _remember(_make()[0], PERSON, url) == ""


def test_address_and_image_type() -> None:
    """The signed address stays unchanged, the type comes from the data."""
    assert str(allowed_url(PICTURE)) == PICTURE
    assert allowed_url("https://media-fra3-1.cdn.whatsapp.net/a.jpg") is not None
    assert image_type(JPEG) == "image/jpeg"
    assert image_type(b"\x89PNG\r\n\x1a\n...") == "image/png"
    assert image_type(b"RIFF1234WEBPVP8 ") == "image/webp"
    assert image_type(b"<svg onload=x>") == ""


async def test_loaded_once_and_kept(web: MagicMock, clock: MagicMock) -> None:
    """A new signature keeps the id; the picture comes from the cache."""
    avatars, _ = _make()
    avatar = _remember(avatars, PERSON, PICTURE)
    assert avatar.startswith("avatar-") and len(avatar) == 31
    first, second = await asyncio.gather(
        avatars.async_get(PERSON, avatar), avatars.async_get(PERSON, avatar)
    )
    assert first == second == (JPEG, "image/jpeg")
    assert _remember(avatars, PERSON, PICTURE.replace("oe=1", "oe=2")) == avatar
    await avatars.async_get(PERSON, avatar)
    web.get.assert_called_once()
    assert str(web.get.call_args.args[0]) == PICTURE
    assert web.get.call_args.kwargs["allow_redirects"] is False


async def test_only_the_current_picture_of_the_chat(
    web: MagicMock, clock: MagicMock
) -> None:
    """Changed or removed pictures and ids of other chats are not served."""
    avatars, _ = _make()
    old = _remember(avatars, PERSON, PICTURE)
    await avatars.async_get(PERSON, old)
    other = _remember(avatars, GROUP, PICTURE)
    assert other != old
    new = _remember(avatars, PERSON, PICTURE.replace("one", "two"))
    assert new != old
    assert avatars._cache_bytes == 0
    for chat, avatar in ((PERSON, old), (GROUP, new), ("unknown@c.us", old), (PERSON, "")):
        with pytest.raises(MessengerError):
            await avatars.async_get(chat, avatar)
    assert _remember(avatars, PERSON, None) == ""
    with pytest.raises(MessengerError):
        await avatars.async_get(PERSON, new)
    web.get.assert_called_once()


async def test_removed_while_loading(web: MagicMock, clock: MagicMock) -> None:
    """A picture removed during the download is neither served nor kept."""
    avatars, _ = _make()
    avatar = _remember(avatars, PERSON, PICTURE)

    def get(*args: object, **kwargs: object) -> _Response:
        avatars.clear()
        return _Response()

    web.get.side_effect = get
    with pytest.raises(MessengerError):
        await avatars.async_get(PERSON, avatar)
    assert not avatars._cache


@pytest.mark.parametrize(
    "response",
    [
        _Response(status=400),
        _Response(status=302),
        _Response(body=b"<html>"),
        _Response(body=JPEG + bytes(4 * AVATAR_MAX_BYTES)),
    ],
)
async def test_unusable_picture_is_remembered(
    web: MagicMock, clock: MagicMock, response: _Response
) -> None:
    """One attempt, then initials until the waiting time is over."""
    web.get.side_effect = lambda *args, **kwargs: response
    avatars, renew = _make()
    avatar = _remember(avatars, PERSON, PICTURE)
    for _ in range(2):
        with pytest.raises(MessengerError):
            await avatars.async_get(PERSON, avatar)
    web.get.assert_called_once()
    renew.assert_not_awaited()
    assert response.sent <= AVATAR_MAX_BYTES + 65536
    assert _remember(avatars, PERSON, PICTURE) == ""
    clock.return_value += AVATAR_MISS_SECONDS
    assert _remember(avatars, PERSON, PICTURE) == avatar


async def test_expired_address_is_renewed_once(web: MagicMock, clock: MagicMock) -> None:
    """The gateway is asked only when WhatsApp refuses the old address."""
    fresh = PICTURE.replace("oe=1", "oe=9")
    web.get.side_effect = [_Response(status=403), _Response()]
    avatars, renew = _make(fresh)
    avatar = _remember(avatars, PERSON, PICTURE)
    assert await avatars.async_get(PERSON, avatar) == (JPEG, "image/jpeg")
    renew.assert_awaited_once_with(PERSON)
    assert str(web.get.call_args.args[0]) == fresh


@pytest.mark.parametrize(
    "renewed", [None, "https://example.org/a.jpg", PICTURE.replace("one", "two")]
)
async def test_no_fresh_address(web: MagicMock, clock: MagicMock, renewed: Any) -> None:
    """No, a foreign or another picture: initials until the next chat list."""
    web.get.side_effect = lambda *args, **kwargs: _Response(status=410)
    avatars, _ = _make(renewed)
    avatar = _remember(avatars, PERSON, PICTURE)
    with pytest.raises(MessengerError):
        await avatars.async_get(PERSON, avatar)
    web.get.assert_called_once()


async def test_one_after_the_other(web: MagicMock, clock: MagicMock) -> None:
    """Many visible chats load slowly and never at the same time."""
    started: list[float] = []

    def get(*args: object, **kwargs: object) -> _Response:
        started.append(clock.return_value)
        return _Response()

    web.get.side_effect = get
    avatars, _ = _make()
    chats = [(f"1555000000{n}@c.us", PICTURE.replace("one", str(n))) for n in range(4)]
    ids = [(chat, _remember(avatars, chat, url)) for chat, url in chats]
    await asyncio.gather(*(avatars.async_get(chat, avatar) for chat, avatar in ids))
    gaps = [b - a for a, b in pairwise(started)]
    assert len(gaps) == 3 and all(gap >= AVATAR_GAP_SECONDS * 0.99 for gap in gaps)


@pytest.mark.parametrize(
    "error",
    [
        aiohttp.ClientError("x"),
        TimeoutError(),
        [_Response(status=503)],
        [_Response(status=429)],
    ],
)
async def test_network_error_pauses_all(
    web: MagicMock, clock: MagicMock, error: Any
) -> None:
    """Without a network or server the other pictures fail at once and return later."""
    web.get.side_effect = error
    avatars, _ = _make()
    person = _remember(avatars, PERSON, PICTURE)
    group = _remember(avatars, GROUP, PICTURE)
    for chat, avatar in ((PERSON, person), (GROUP, group)):
        with pytest.raises(MessengerError):
            await avatars.async_get(chat, avatar)
    web.get.assert_called_once()
    web.get.side_effect = lambda *args, **kwargs: _Response()
    clock.return_value += AVATAR_PAUSE_SECONDS
    assert (await avatars.async_get(PERSON, person))[0] == JPEG


async def test_cache_is_limited(web: MagicMock, clock: MagicMock) -> None:
    """The oldest pictures leave when the cache is full."""
    avatars, _ = _make()
    first = _remember(avatars, PERSON, PICTURE)
    second = _remember(avatars, GROUP, PICTURE)
    with patch.object(avatars_module, "AVATAR_CACHE_BYTES", len(JPEG)):
        await avatars.async_get(PERSON, first)
        await avatars.async_get(GROUP, second)
    assert list(avatars._cache) == [second]
    assert avatars._cache_bytes == len(JPEG)


async def test_module_serves_person_and_group(web: MagicMock, clock: MagicMock) -> None:
    """The chat list carries the ids, the media path returns the pictures."""
    hub = MagicMock()
    module = WahaWhatsAppModule(MagicMock(), hub, "http://127.0.0.1:3000", "key", "default")
    module.status = STATUS_CONNECTED
    with patch.object(module._client, "request", AsyncMock()) as request:
        request.return_value = [
            {"id": PERSON, "name": "Alex", "picture": PICTURE},
            {"id": GROUP, "name": "Garden", "picture": PICTURE},
            {"id": "15550000002@c.us", "name": "Sam", "picture": None},
        ]
        person, group, empty = await module.async_list_chats(10)
        assert empty["avatar_id"] == ""
        request.assert_awaited_once()
        for chat in (person, group):
            assert await module.async_get_media(chat["id"], chat["avatar_id"]) == (
                JPEG,
                "image/jpeg",
            )
        # Neither the message API nor the profile lookup was needed
        request.assert_awaited_once()

        request.return_value = {"url": PICTURE}
        assert await module._async_renew_avatar(GROUP) == PICTURE
        request.assert_awaited_with(
            "GET", f"/api/default/chats/{GROUP}/picture", params={"refresh": "true"}
        )
        request.return_value = "error"
        assert await module._async_renew_avatar(GROUP) is None

        await module.async_logout()
        with pytest.raises(MessengerError):
            await module.async_get_media(GROUP, group["avatar_id"])


async def test_addresses_are_limited() -> None:
    """Chats that left the list do not pile up."""
    avatars, _ = _make()
    with patch.object(avatars_module, "AVATAR_CACHE_ENTRIES", 2):
        for number in range(5):
            _remember(avatars, f"1555000000{number}@c.us", PICTURE)
    assert list(avatars._urls) == ["15550000003@c.us", "15550000004@c.us"]


async def test_stopped_while_waiting(web: MagicMock, clock: MagicMock) -> None:
    """Nothing is requested after a stop, not even for waiting pictures."""
    avatars, _ = _make()
    person = _remember(avatars, PERSON, PICTURE)
    group = _remember(avatars, GROUP, PICTURE)
    await avatars.async_get(PERSON, person)

    async def sleep(seconds: float) -> None:
        avatars.clear()

    with (
        patch.object(avatars_module.asyncio, "sleep", sleep),
        pytest.raises(MessengerError),
    ):
        await avatars.async_get(GROUP, group)
    web.get.assert_called_once()


@pytest.mark.parametrize("status", [400, 403, 503])
async def test_stopped_while_loading(
    web: MagicMock, clock: MagicMock, status: int
) -> None:
    """An error that arrives after a stop starts nothing and leaves nothing."""
    avatars, renew = _make(PICTURE)
    avatar = _remember(avatars, PERSON, PICTURE)

    def get(*args: object, **kwargs: object) -> _Response:
        avatars.clear()
        return _Response(status=status)

    web.get.side_effect = get
    with pytest.raises(MessengerError):
        await avatars.async_get(PERSON, avatar)
    web.get.assert_called_once()
    renew.assert_not_awaited()
    assert not avatars._missing
    assert avatars._paused_until == 0.0


async def test_stopped_while_renewing(web: MagicMock, clock: MagicMock) -> None:
    """A fresh address that arrives after a stop is not used."""
    avatars, renew = _make()
    avatar = _remember(avatars, PERSON, PICTURE)

    def answer(chat_id: str) -> str:
        avatars.clear()
        # The same picture is known again, but it belongs to a new session
        _remember(avatars, chat_id, PICTURE)
        return PICTURE

    renew.side_effect = answer
    web.get.side_effect = lambda *args, **kwargs: _Response(status=403)
    with pytest.raises(MessengerError):
        await avatars.async_get(PERSON, avatar)
    web.get.assert_called_once()


def _module() -> WahaWhatsAppModule:
    module = WahaWhatsAppModule(
        MagicMock(), MagicMock(), "http://127.0.0.1:3000", "key", "default"
    )
    module.status = STATUS_CONNECTED
    return module


@pytest.mark.parametrize(
    "bad", ["https://xn--\u00fc.whatsapp.net/a", "https://pps.whatsapp.net/\ud800"]
)
async def test_bad_address_costs_only_its_picture(bad: str) -> None:
    """The other chats of the list are still shown."""
    module = _module()
    chats = [
        {"id": PERSON, "name": "Alex", "picture": bad},
        {"id": GROUP, "name": "Garden", "picture": PICTURE},
    ]
    with patch.object(module._client, "request", AsyncMock(return_value=chats)):
        person, group = await module.async_list_chats(10)
    assert person["avatar_id"] == ""
    assert group["avatar_id"]


async def test_late_chat_list_after_logout() -> None:
    """A chat list that was already on its way brings no addresses back."""
    module = _module()

    async def request(method: str, path: str, **kwargs: object) -> list[dict[str, str]]:
        module._avatars.clear()
        return [{"id": PERSON, "name": "Alex", "picture": PICTURE}]

    with patch.object(module._client, "request", request):
        (chat,) = await module.async_list_chats(10)
    assert chat["avatar_id"] == ""
    assert not module._avatars._urls


@pytest.mark.parametrize(
    ("event", "kept"),
    [
        ({"payload": {"status": "SCAN_QR_CODE"}}, False),
        ({"me": {"id": "15550000009@c.us"}, "payload": {"status": "WORKING"}}, False),
        ({"me": {"id": "15550000001:7@s.whatsapp.net"}, "payload": {"status": "WORKING"}}, True),
        ({"me": {"lid": "1:7@lid"}, "payload": {"status": "WORKING"}}, True),
        ({"me": {"lid": "2@lid"}, "payload": {"status": "WORKING"}}, False),
        (
            {
                "me": {"id": "15550000001@c.us", "lid": "2@lid"},
                "payload": {"status": "WORKING"},
            },
            True,
        ),
        ({"payload": {"status": "WORKING"}}, True),
    ],
)
async def test_another_account_starts_without_pictures(
    event: dict[str, Any], kept: bool
) -> None:
    """Pairing again or another account forgets all pictures."""
    module = _module()
    module._note_account({"id": "15550000001@c.us", "lid": "1@lid"})
    _remember(module._avatars, GROUP, PICTURE)
    await module._handle_event({"event": "session.status", **event})
    assert bool(module._avatars._urls) is kept
    assert ("15550000001@c.us" in module._own_jids) is kept


async def test_no_old_ids_after_linking_again() -> None:
    """The members of the account linked before are no longer the user."""
    module = _module()
    module._note_account({"id": "15550000001@c.us", "lid": "1@lid"})
    module._set_status("SCAN_QR_CODE")
    module._note_account({"lid": "2@lid"})
    module._set_status("WORKING")
    assert module._own_jids == {"2@lid"}


async def test_id_without_a_common_key_is_another_account() -> None:
    """Pictures and ids are only kept if the account is known to be the same."""
    module = _module()
    module._note_account({"id": "15550000001@c.us"})
    _remember(module._avatars, GROUP, PICTURE)
    module._note_account({"lid": "2@lid"})
    assert not module._avatars._urls
    assert module._own_jids == {"2@lid"}


async def test_overtaken_chat_list_brings_no_picture_back(
    web: MagicMock, clock: MagicMock
) -> None:
    """Only the list that was requested last decides about a picture."""
    module = _module()
    person: dict[str, Any] = {"id": PERSON, "name": "Alex", "picture": None}
    group = {"id": GROUP, "name": "Garden", "picture": PICTURE}
    started, proceed = asyncio.Event(), asyncio.Event()

    async def slow(method: str, path: str, **kwargs: object) -> list[dict[str, Any]]:
        started.set()
        await proceed.wait()
        return [{**person, "picture": PICTURE}, {**group, "picture": None}]

    with patch.object(module._client, "request", slow):
        older = asyncio.create_task(module.async_list_chats(10))
        await started.wait()
        with patch.object(
            module._client, "request", AsyncMock(return_value=[person, group])
        ):
            newer = await module.async_list_chats(10)
        proceed.set()
        late = await older
    ids = [chat["avatar_id"] for chat in newer]
    assert ids[0] == "" and ids[1]
    assert [chat["avatar_id"] for chat in late] == ids
    assert list(module._avatars._urls) == [GROUP]


async def test_remembered_decisions_are_limited() -> None:
    """Chats without a picture do not pile up either."""
    avatars, _ = _make()
    with patch.object(avatars_module, "AVATAR_CACHE_ENTRIES", 2):
        for number in range(5):
            _remember(avatars, f"1555000000{number}@c.us", None)
    assert len(avatars._decided) == 2


@pytest.mark.parametrize(
    ("answer", "pause"),
    [
        (_Response(b"busy", 503), True),
        (_Response(b"slow down", 429), True),
        (aiohttp.ClientError("x"), True),
        (_Response(b"bad", 400), False),
        (_Response(status=404), False),
    ],
)
async def test_gateway_error_while_renewing(
    web: MagicMock, clock: MagicMock, answer: Any, pause: bool
) -> None:
    """A gateway problem is a short pause, a refusal costs only this picture."""
    module = _module()
    avatar = _remember(module._avatars, PERSON, PICTURE)
    web.get.side_effect = lambda *args, **kwargs: _Response(status=403)
    session = MagicMock()
    session.request.side_effect = [answer]
    with (
        patch.object(whatsapp_waha, "async_get_clientsession", return_value=session),
        pytest.raises(MessengerError),
    ):
        await module.async_get_media(PERSON, avatar)
    assert bool(module._avatars._paused_until) is pause
    assert (avatar in module._avatars._missing) is not pause
