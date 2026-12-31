"""Dream jar post: nothing reaches the child's room before a parent releases it."""

from __future__ import annotations

from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from test_live_call_log import _setup

from custom_components.chatassistant import dream_post
from custom_components.chatassistant.access import get_access
from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.dream_post import (
    DROP_AFTER_S,
    NOTIFICATION_ID,
    STORE_KEY,
    DreamPost,
    get_dream_post,
    in_window,
)
from homeassistant.components.persistent_notification import (
    _async_get_or_create_notifications,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

OGG = b"OggS" + b"\x00" * 200
CLIENT_ID = "https://example.com/app"


class Person:
    """A signed-in user with a websocket and an http client."""

    def __init__(self, user: Any, ws: Any, http: Any) -> None:
        self.user, self.ws, self.http = user, ws, http

    async def cmd(self, action: str, **data: Any) -> dict[str, Any]:
        await self.ws.send_json_auto_id(
            {"type": "chatassistant/dream_post", "action": action, **data}
        )
        return dict(await self.ws.receive_json())

    async def ok(self, action: str, **data: Any) -> Any:
        res = await self.cmd(action, **data)
        assert res["success"], res
        return res["result"]

    async def error(self, action: str, **data: Any) -> str:
        res = await self.cmd(action, **data)
        assert not res["success"], res
        error = res["error"]
        return str(error.get("translation_key") or error["code"])

    async def upload(
        self,
        data: bytes = OGG,
        mime: str = "audio/ogg;codecs=opus",
        dream: str = "stars",
        seconds: str = "12.34",
    ) -> tuple[int, Any]:
        form = aiohttp.FormData()
        form.add_field("file", data, content_type=mime, filename="voice.ogg")
        form.add_field("dream", dream)
        form.add_field("seconds", seconds)
        response = await self.http.post("/api/chatassistant/dream_post", data=form)
        body = (
            await response.json()
            if response.content_type == "application/json"
            else None
        )
        return response.status, body

    async def play(self, jar_id: str) -> tuple[int, bytes]:
        response = await self.http.get(f"/api/chatassistant/dream_post/{jar_id}")
        return response.status, await response.read()


async def _person(
    hass: HomeAssistant, hass_ws_client: Any, hass_client: Any, name: str
) -> Person:
    user = await hass.auth.async_create_user(name, group_ids=["system-users"])
    refresh = await hass.auth.async_create_refresh_token(user, CLIENT_ID)
    token = hass.auth.async_create_access_token(refresh)
    return Person(user, await hass_ws_client(hass, token), await hass_client(token))


@pytest.fixture(autouse=True)
def own_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the recordings of each test apart."""
    monkeypatch.setattr(dream_post, "jar_dir", lambda _hass: tmp_path / "dream_post")


@pytest.fixture
async def home(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_admin_user: Any,
) -> dict[str, Person]:
    """A parent (administrator), a grandmother and the child's tablet."""
    await _setup(hass)
    parent = Person(hass_admin_user, await hass_ws_client(hass), await hass_client())
    return {
        "parent": parent,
        "grandma": await _person(hass, hass_ws_client, hass_client, "Grandma"),
        "child": await _person(hass, hass_ws_client, hass_client, "Child tablet"),
    }


async def _on(home: dict[str, Person], **settings: Any) -> None:
    await home["parent"].ok("configure", enabled=True, **settings)


async def _jar(home: dict[str, Person], who: str = "grandma") -> str:
    status, body = await home[who].upload()
    assert status == HTTPStatus.OK, body
    return str(body["id"])


def _hour_window(inside: bool) -> list[int]:
    """A night window that does or does not contain the current local hour."""
    hour = dt_util.now().hour
    start = hour if inside else (hour + 1) % 24
    return [start, (start + 1) % 24]


async def test_off_until_switched_on(home: dict[str, Person]) -> None:
    status, body = await home["grandma"].upload()
    assert status == HTTPStatus.BAD_REQUEST
    assert body["code"] == "dream_post_off"
    result = await home["child"].ok("list")
    assert result["settings"]["enabled"] is False
    assert result["jars"] == []


async def test_child_sees_nothing_before_release(
    hass: HomeAssistant, home: dict[str, Person]
) -> None:
    await _on(home)
    jar_id = await _jar(home)

    # Unreleased: not listed, not playable, not openable in the child's room
    assert (await home["child"].ok("list"))["jars"] == []
    assert (await home["child"].play(jar_id))[0] == HTTPStatus.NOT_FOUND
    assert await home["child"].error("open", jar_id=jar_id) == "dream_post_missing"
    # The sender sees the own jar but cannot open it either
    own = (await home["grandma"].ok("list"))["jars"]
    assert [j["own"] for j in own] == [True]
    assert own[0]["sender"] == home["grandma"].user.id
    assert (
        await home["grandma"].error("open", jar_id=jar_id) == "dream_post_not_released"
    )
    assert (await home["grandma"].play(jar_id)) == (HTTPStatus.OK, OGG)

    # The parent listens first, then releases
    seen = (await home["parent"].ok("list"))["jars"]
    assert seen[0]["released"] is False
    assert seen[0]["sender"] == home["grandma"].user.id
    assert seen[0]["seconds"] == 12.3
    assert seen[0]["mime"] == "audio/ogg"
    assert (await home["parent"].play(jar_id)) == (HTTPStatus.OK, OGG)
    released = (await home["parent"].ok("release", jar_id=jar_id))["jars"][0]
    assert released["released"] is True

    child = (await home["child"].ok("list"))["jars"]
    assert [j["id"] for j in child] == [jar_id]
    # Who sent it is not passed on to the child's room
    assert child[0]["sender"] is None
    assert child[0]["own"] is False
    response = await home["child"].http.get(f"/api/chatassistant/dream_post/{jar_id}")
    assert response.status == HTTPStatus.OK
    assert response.headers["Content-Type"] == "audio/ogg"
    assert response.headers["Cache-Control"] == "private, no-store"
    assert (dream_post.jar_dir(hass) / f"{jar_id}.ogg").read_bytes() == OGG


async def test_parents_hear_about_a_waiting_jar(
    hass: HomeAssistant, home: dict[str, Person]
) -> None:
    """One notification without names, gone once every jar is released or deleted."""
    waiting = _async_get_or_create_notifications(hass)
    await _on(home)
    own = await _jar(home, "parent")
    assert NOTIFICATION_ID not in waiting
    first, second = await _jar(home), await _jar(home)
    note = waiting[NOTIFICATION_ID]
    assert note["title"] == "Dream jar post"
    assert "Grandma" not in note["message"]
    await home["parent"].ok("release", jar_id=own)
    await home["parent"].ok("release", jar_id=first)
    assert NOTIFICATION_ID in waiting
    await home["grandma"].ok("delete", jar_id=second)
    assert NOTIFICATION_ID not in waiting


async def test_only_parents_release_keep_and_configure(home: dict[str, Person]) -> None:
    await _on(home)
    jar_id = await _jar(home)
    for who in ("grandma", "child"):
        assert await home[who].error("release", jar_id=jar_id) == "unauthorized"
        assert await home[who].error("keep", jar_id=jar_id) == "unauthorized"
        assert await home[who].error("configure", enabled=False) == "unauthorized"
    assert (await home["parent"].ok("list"))["settings"]["enabled"] is True
    assert await home["parent"].error("release", jar_id="x" * 22) == "dream_post_missing"


async def test_at_night_only_a_tap_opens(home: dict[str, Person]) -> None:
    await _on(home, night=_hour_window(inside=True))
    jar_id = await _jar(home)
    await home["parent"].ok("release", jar_id=jar_id)

    assert (
        await home["child"].error("open", jar_id=jar_id, trigger="music")
        == "dream_post_tap_only"
    )
    assert (await home["child"].ok("list"))["jars"][0]["opened_at"] is None
    opened = await home["child"].ok("open", jar_id=jar_id, trigger="tap")
    assert opened["opened_at"] is not None
    assert opened["expires"] == opened["opened_at"] + DROP_AFTER_S
    # Opening again keeps the first time
    again = await home["child"].ok("open", jar_id=jar_id)
    assert again["opened_at"] == opened["opened_at"]


async def test_by_day_the_music_opens_it(home: dict[str, Person]) -> None:
    await _on(home, night=_hour_window(inside=False))
    jar_id = await _jar(home)
    await home["parent"].ok("release", jar_id=jar_id)
    opened = await home["child"].ok("open", jar_id=jar_id, trigger="music")
    assert opened["opened_at"] is not None
    kept = (await home["parent"].ok("keep", jar_id=jar_id))["jars"][0]
    assert kept["kept"] is True
    assert kept["expires"] is None
    unkept = (await home["parent"].ok("keep", jar_id=jar_id, keep=False))["jars"][0]
    assert unkept["expires"] is not None


@pytest.mark.parametrize(
    ("upload", "status", "code"),
    [
        ({"mime": "video/mp4"}, HTTPStatus.BAD_REQUEST, "dream_post_format"),
        ({"mime": "text/html"}, HTTPStatus.BAD_REQUEST, "dream_post_format"),
        ({"seconds": "61"}, HTTPStatus.BAD_REQUEST, "dream_post_length"),
        ({"seconds": "0"}, HTTPStatus.BAD_REQUEST, "dream_post_length"),
        ({"seconds": "nan"}, HTTPStatus.BAD_REQUEST, "dream_post_length"),
        ({"seconds": "inf"}, HTTPStatus.BAD_REQUEST, "dream_post_length"),
        ({"seconds": "soon"}, HTTPStatus.BAD_REQUEST, None),
        ({"data": b""}, HTTPStatus.BAD_REQUEST, "dream_post_length"),
        ({"data": b"0" * (3 * 1024 * 1024 + 1)}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, None),
        ({"dream": "Sterne!"}, HTTPStatus.BAD_REQUEST, "dream_post_dream"),
        ({"dream": ""}, HTTPStatus.BAD_REQUEST, "dream_post_dream"),
    ],
)
async def test_upload_limits(
    hass: HomeAssistant,
    home: dict[str, Person],
    upload: dict[str, Any],
    status: int,
    code: str | None,
) -> None:
    await _on(home)
    got, body = await home["grandma"].upload(**upload)
    assert got == status, body
    if code is not None:
        assert body["code"] == code
    assert (await home["parent"].ok("list"))["jars"] == []
    folder = dream_post.jar_dir(hass)
    assert not folder.exists() or not any(folder.iterdir())


async def test_not_multipart(home: dict[str, Person]) -> None:
    response = await home["grandma"].http.post(
        "/api/chatassistant/dream_post", json={"dream": "stars"}
    )
    assert response.status == HTTPStatus.BAD_REQUEST


async def test_at_most_thirty_jars(
    home: dict[str, Person], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dream_post, "MAX_JARS", 2)
    await _on(home)
    first = await _jar(home)
    await _jar(home, "parent")
    status, body = await home["grandma"].upload()
    assert status == HTTPStatus.BAD_REQUEST
    assert body["code"] == "dream_post_full"
    await home["grandma"].ok("delete", jar_id=first)
    await _jar(home)


async def test_delete_removes_the_recording(
    hass: HomeAssistant, home: dict[str, Person]
) -> None:
    await _on(home)
    mine = await _jar(home)
    other = await _jar(home, "parent")
    await home["parent"].ok("release", jar_id=other)
    # The child may see the parent's jar but not delete it
    assert await home["child"].error("delete", jar_id=other) == "dream_post_missing"
    assert await home["child"].error("delete", jar_id=mine) == "dream_post_missing"
    left = (await home["grandma"].ok("delete", jar_id=mine))["jars"]
    assert [j["id"] for j in left] == [other]
    assert not (dream_post.jar_dir(hass) / f"{mine}.ogg").exists()
    assert (await home["grandma"].play(mine))[0] == HTTPStatus.NOT_FOUND
    await home["parent"].ok("delete", jar_id=other)
    assert not any(dream_post.jar_dir(hass).iterdir())


async def test_opened_jars_go_after_thirty_days(
    hass: HomeAssistant, home: dict[str, Person], monkeypatch: pytest.MonkeyPatch
) -> None:
    await _on(home, night=_hour_window(inside=False))
    ids = [await _jar(home) for _ in range(3)]
    for jar_id in ids[:2]:
        await home["parent"].ok("release", jar_id=jar_id)
        await home["child"].ok("open", jar_id=jar_id)
    await home["parent"].ok("keep", jar_id=ids[1])
    post = get_dream_post(hass)
    assert await post.async_prune() == 0

    later = dream_post._now() + DROP_AFTER_S + 1
    monkeypatch.setattr(dream_post, "_now", lambda: later)
    assert await post.async_prune() == 1
    left = {j["id"] for j in (await home["parent"].ok("list"))["jars"]}
    # Kept and never opened jars stay
    assert left == set(ids[1:])
    assert not (dream_post.jar_dir(hass) / f"{ids[0]}.ogg").exists()


async def test_survives_a_reload(hass: HomeAssistant, home: dict[str, Person]) -> None:
    await _on(home, night=[20, 7])
    jar_id = await _jar(home)
    await home["parent"].ok("release", jar_id=jar_id)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    result = await home["child"].ok("list")
    assert result["settings"]["enabled"] is True
    assert result["settings"]["night"] == [20, 7]
    assert [j["id"] for j in result["jars"]] == [jar_id]
    assert (await home["child"].play(jar_id)) == (HTTPStatus.OK, OGG)


async def test_unloaded(hass: HomeAssistant, home: dict[str, Person]) -> None:
    await _on(home)
    jar_id = await _jar(home)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(HomeAssistantError):
        get_dream_post(hass)
    assert (await home["parent"].play(jar_id))[0] == HTTPStatus.SERVICE_UNAVAILABLE
    status, body = await home["parent"].upload()
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert body["code"] == "not_loaded"


async def test_store_failure(
    home: dict[str, Person], monkeypatch: pytest.MonkeyPatch
) -> None:
    await _on(home)

    def broken(*_args: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(dream_post, "_write", broken)
    status, body = await home["grandma"].upload()
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert body["code"] == "dream_post_store"
    assert (await home["parent"].ok("list"))["jars"] == []


async def test_missing_file_and_bad_ids(
    hass: HomeAssistant, home: dict[str, Person]
) -> None:
    await _on(home)
    jar_id = await _jar(home)
    (dream_post.jar_dir(hass) / f"{jar_id}.ogg").unlink()
    assert (await home["parent"].play(jar_id))[0] == HTTPStatus.NOT_FOUND
    assert (await home["parent"].play("not-a-jar"))[0] == HTTPStatus.NOT_FOUND
    # Deleting a jar whose file is already gone still works
    await home["parent"].ok("delete", jar_id=jar_id)
    res = await home["parent"].cmd("open", jar_id="../../x")
    assert res["error"]["code"] == "invalid_format"


async def test_users_without_the_baby_monitor(
    hass: HomeAssistant, home: dict[str, Person]
) -> None:
    await _on(home)
    jar_id = await _jar(home)
    await home["parent"].ok("release", jar_id=jar_id)
    get_access(hass)._areas[home["child"].user.id] = frozenset({"chat"})
    assert (await home["child"].upload())[0] == HTTPStatus.FORBIDDEN
    assert (await home["child"].play(jar_id))[0] == HTTPStatus.FORBIDDEN
    assert (await home["child"].cmd("list"))["success"] is False


async def test_removed_user_takes_the_jars(
    hass: HomeAssistant, hass_client: Any, home: dict[str, Person]
) -> None:
    await _on(home)
    # Without an open websocket, which the removal would close mid-test
    user = await hass.auth.async_create_user("Aunt", group_ids=["system-users"])
    refresh = await hass.auth.async_create_refresh_token(user, CLIENT_ID)
    aunt = Person(user, None, await hass_client(hass.auth.async_create_access_token(refresh)))
    status, body = await aunt.upload()
    assert status == HTTPStatus.OK, body
    gone = body["id"]
    stays = await _jar(home, "parent")
    await hass.auth.async_remove_user(user)
    await hass.async_block_till_done()
    assert [j["id"] for j in (await home["parent"].ok("list"))["jars"]] == [stays]
    assert not (dream_post.jar_dir(hass) / f"{gone}.ogg").exists()


async def test_broken_store_is_ignored(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    good = {
        "jar_id": "a" * 22,
        "sender": "u",
        "dream": "moon",
        "mime": "audio/mp4",
        "size": 3,
        "seconds": 3,
        "created": 1.0,
        "released_by": "p",
        "opened_at": None,
    }
    hass_storage[STORE_KEY] = {
        "version": 1,
        "key": STORE_KEY,
        "data": {
            "enabled": True,
            "night": [25, 6],
            "jars": [
                good,
                {**good, "jar_id": "short"},
                {**good, "jar_id": "b" * 22, "mime": "text/html"},
                {**good, "jar_id": "c" * 22, "dream": "A B"},
                {**good, "jar_id": "d" * 22, "size": "many"},
                {"jar_id": "e" * 22},
                "junk",
            ],
        },
    }
    post = DreamPost(hass)
    await post.async_load()
    assert post.enabled is True
    assert post.night == (21, 6)
    jars = post.list_for("p", True)
    assert [j["id"] for j in jars] == ["a" * 22]
    jar = post.get("a" * 22)
    assert jar is not None
    assert post.path_for(jar).name == "a" * 22 + ".m4a"


async def test_store_not_a_dict(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    hass_storage[STORE_KEY] = {"version": 1, "key": STORE_KEY, "data": ["x"]}
    post = DreamPost(hass)
    await post.async_load()
    assert post.enabled is False
    assert post.list_for("p", True) == []


def test_unlink_errors(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    dream_post._unlink(tmp_path / "gone.ogg")
    folder = tmp_path / "folder.ogg"
    folder.mkdir()
    dream_post._unlink(folder)
    assert "Could not delete a dream jar recording" in caplog.text


@pytest.mark.parametrize(
    ("hour", "start", "end", "inside"),
    [
        (22, 21, 6, True),
        (3, 21, 6, True),
        (6, 21, 6, False),
        (12, 21, 6, False),
        (21, 21, 6, True),
        (13, 12, 14, True),
        (14, 12, 14, False),
        (11, 12, 14, False),
        (5, 5, 5, False),
    ],
)
def test_night_window(hour: int, start: int, end: int, inside: bool) -> None:
    assert in_window(datetime(2026, 12, 26, hour, 30), start, end) is inside
