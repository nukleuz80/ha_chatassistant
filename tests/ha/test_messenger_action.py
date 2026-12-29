"""Action send_messenger_message for automations (#771)."""

from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_live_privacy_v3 import _setup

from custom_components.chatassistant import messenger_action
from custom_components.chatassistant.const import CONF_ACTION_CONTACTS
from custom_components.chatassistant.messenger.base import (
    MessengerError,
    MessengerSendUnconfirmedError,
)
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers.service import async_get_all_descriptions

DOMAIN = "chatassistant"
SERVICE = "send_messenger_message"
JPEG = b"\xff\xd8\xff\xe0picture"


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
        return {"id": f"m{len(self.sent)}", "chat_id": chat_id, "out": True}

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
    entry = await _setup(hass, **options)
    hub = hass.data[DOMAIN]["messenger_hub"]
    hub.modules = {m.key: m for m in mods}
    events: list[dict[str, Any]] = []
    hub.emit = events.append
    hass.data.pop(messenger_action._SENT, None)
    return entry, events


async def _send(hass: HomeAssistant, context: Context | None = None, **data: Any) -> Any:
    return await hass.services.async_call(
        DOMAIN, SERVICE, data, blocking=True, return_response=True, context=context
    )


def _camera(monkeypatch: pytest.MonkeyPatch, image: Any) -> AsyncMock:
    camera = AsyncMock(side_effect=image) if isinstance(image, Exception) else AsyncMock(
        return_value=image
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
    # The list is read once for all contacts
    assert wa.listed == 1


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
        hass, Context(user_id=hass_admin_user.id), messenger="whatsapp", contact="c1", message="Hi"
    )
    await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert len(wa.sent) == 2


@pytest.mark.parametrize(
    ("data", "key", "error"),
    [
        ({"contact": "c1", "message": "  "}, "messenger_action_empty", ServiceValidationError),
        ({"messenger": "telegram", "contact": "c1"}, "messenger_action_disabled", ServiceValidationError),
        ({"contact": "Nobody"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": "Old Chat"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": "import_c5"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": "!!!"}, "messenger_action_unknown", ServiceValidationError),
        ({"contact": ["c1", "SAM"]}, "messenger_action_ambiguous", ServiceValidationError),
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


async def test_offline_or_unreadable_messenger(hass: HomeAssistant) -> None:
    wa = _wa()
    await _ready(hass, wa)
    wa.status = "connecting"
    with pytest.raises(HomeAssistantError) as caught:
        await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert caught.value.translation_key == "messenger_action_offline"
    wa.status = "connected"
    wa.list_error = TimeoutError()
    with pytest.raises(HomeAssistantError) as caught:
        await _send(hass, messenger="whatsapp", contact="c1", message="Hi")
    assert caught.value.translation_key == "messenger_action_chats"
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
        hass, messenger="playstation", contact="Party", message="Doorbell",
        camera_entity="camera.front",
    )
    assert ps.sent == [("g1", "photo", ""), ("g1", "text", "Doorbell")]
    assert result["messages"][0]["message_id"] == "m2"
    await _send(hass, messenger="playstation", contact="g1", camera_entity="camera.front")
    assert ps.sent[-1] == ("g1", "photo", "")


@pytest.mark.parametrize(
    ("image", "key"),
    [
        (HomeAssistantError("offline"), "messenger_action_camera"),
        (TimeoutError(), "messenger_action_camera"),
        (SimpleNamespace(content=b"GIF89a", content_type="image/gif"), "messenger_action_picture"),
        (SimpleNamespace(content=b"not png", content_type="image/png"), "messenger_action_picture"),
        (
            SimpleNamespace(content=b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024), content_type="image/png"),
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
            hass, messenger="whatsapp", contact="c1", message="Hi", camera_entity="camera.front"
        )
    assert caught.value.translation_key == key
    assert wa.sent == []


async def test_png_snapshot_is_sent_as_png(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    wa = _wa()
    await _ready(hass, wa)
    seen: list[Any] = []

    async def media(chat_id: str, item: Any, caption: str, reply_to: Any = None) -> dict[str, Any]:
        seen.append(item)
        return {}

    monkeypatch.setattr(wa, "async_send_media", media)
    png = b"\x89PNG\r\n\x1a\nimage"
    _camera(monkeypatch, SimpleNamespace(content=png, content_type="image/png"))
    result = await _send(hass, messenger="whatsapp", contact="c1", camera_entity="camera.front")
    assert (seen[0].mime, seen[0].filename) == ("image/png", "snapshot.png")
    # A send without a message ID still counts, but shows nothing in the card
    assert result["messages"][0]["message_id"] == ""


async def test_messenger_without_pictures(hass: HomeAssistant) -> None:
    wa = _Mod("whatsapp", "WhatsApp", [{"id": "c1", "name": "Alex"}], media=False)
    await _ready(hass, wa)
    with pytest.raises(ServiceValidationError) as caught:
        await _send(hass, messenger="whatsapp", contact="c1", camera_entity="camera.front")
    assert caught.value.translation_key == "messenger_action_no_picture"


async def test_failed_sends_continue_and_are_named(hass: HomeAssistant) -> None:
    """A failure does not stop the others; an unclear send is never repeated."""
    wa = _wa()
    await _ready(hass, wa)
    wa.fail = {"c1": MessengerError("down"), "c3": MessengerSendUnconfirmedError("?")}
    with pytest.raises(HomeAssistantError) as caught:
        await _send(hass, messenger="whatsapp", contact=["c1", "c2", "c3"], message="Hi")
    assert caught.value.translation_key == "messenger_action_failed"
    assert caught.value.translation_placeholders == {
        "failed": "Alex Example", "unclear": "Sam", "sent": "1",
    }
    assert wa.sent == [("c2", "text", "Hi")]
    wa.fail = {"c2": TimeoutError()}
    with pytest.raises(HomeAssistantError) as caught:
        await _send(hass, messenger="whatsapp", contact="c2", message="Hi")
    assert caught.value.translation_placeholders == {"failed": "-", "unclear": "Family Group", "sent": "0"}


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


async def test_selector_lists_only_chosen_chats(hass: HomeAssistant) -> None:
    entry, _ = await _ready(hass, _wa(), **{CONF_ACTION_CONTACTS: CHOSEN})
    descriptions = await async_get_all_descriptions(hass)
    fields = descriptions[DOMAIN][SERVICE]["fields"]
    assert fields["contact"]["selector"]["select"]["options"] == [
        {"value": "c9", "label": "Neighbour · WhatsApp"},
        {"value": "t1", "label": "Team · Telegram"},
    ]
    assert descriptions[DOMAIN][SERVICE]["response"] == {"optional": True}
    assert await hass.config_entries.async_unload(entry.entry_id)
    descriptions = await async_get_all_descriptions(hass)
    assert descriptions[DOMAIN][SERVICE]["fields"]["contact"]["selector"]["select"]["options"] == []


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
    offline = _Mod("telegram", "Telegram", [{"id": "t2", "name": "Hidden"}], status="stopped")
    broken = _Mod("signal", "Signal", [])
    broken.list_error = MessengerError("down")
    other = _Mod("whatsapp_extra", "Other", [{"id": "o1", "name": "Other"}])
    entry, _ = await _ready(
        hass, wa, offline, broken, other,
        **{CONF_ACTION_CONTACTS: [{"module": "telegram", "id": "t1", "name": "Team"}]},
    )
    form = await _contacts_form(hass, entry)
    assert form["type"] is FlowResultType.FORM and form["step_id"] == "action_contacts"
    schema = form["data_schema"].schema
    field = next(k for k in schema if str(k) == "contacts")
    options = schema[field].config["options"]
    assert [o["value"] for o in options] == [
        "telegram:t1", "whatsapp:c1", "whatsapp:c2", "whatsapp:c3", "whatsapp:c4",
    ]
    assert field.default() == ["telegram:t1"]
    saved = await hass.config_entries.options.async_configure(
        form["flow_id"], {"contacts": ["whatsapp:c2"]}
    )
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_ACTION_CONTACTS] == [
        {"module": "whatsapp", "id": "c2", "name": "Family Group"}
    ]


async def test_options_step_without_chats(hass: HomeAssistant) -> None:
    entry, _ = await _ready(hass)
    result = await _contacts_form(hass, entry)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_action_contacts"
