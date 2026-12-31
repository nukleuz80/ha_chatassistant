from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.chatassistant import call_media, ringtones, views
from custom_components.chatassistant.messenger.base import MessengerError
from homeassistant.exceptions import HomeAssistantError


def test_rate_limit_windows():
    limiter = views._RemoteRateLimiter()
    for _ in range(views._RATE_BURST_MAX):
        assert limiter.allow("client", now=0)
    assert not limiter.allow("client", now=0)
    assert limiter.allow("client", now=views._RATE_BURST_WINDOW + 1)
    for _ in range(views._RATE_FAIL_MAX):
        limiter.record_failure("second", now=0)
    assert not limiter.allow("second", now=0)
    assert limiter.allow("second", now=views._RATE_FAIL_WINDOW + 1)


async def test_remote_request_validation(hass):
    manager = Mock(remote_enabled=False, shared_secret="")
    manager.friends.by_secret.return_value = None
    manager.async_handle_remote_signal = AsyncMock(side_effect=RuntimeError)
    view = views.ChatAssistantRemoteSignalView(hass, manager)
    request = Mock(remote="client", headers={})
    request.json = AsyncMock(side_effect=[ValueError, [], {"secret": 123}, {}, {}])
    for expected in [400, 400, 403]:
        assert (await view.post(request)).status == expected
    manager.remote_enabled = True
    manager.shared_secret = "short"
    assert (await view.post(request)).status == 403
    manager.async_handle_remote_signal.assert_not_awaited()
    manager.shared_secret = "x" * 24
    request.headers[views.HEADER_AUTH_KEY] = manager.shared_secret
    assert (await view.post(request)).status == 500


async def test_snapshot_response(hass, tmp_path):
    view = views.ChatAssistantSnapshotView(hass)
    name = "snap_123_0123456789abcdef.jpg"
    with patch.object(type(hass.config), "path", return_value=str(tmp_path / name)):
        assert (await view.get({}, name)).status == 404
        (tmp_path / name).touch()
        assert (await view.get({}, "../" + name)).status == 404
        response = await view.get({}, name)
    assert response.status == 200 and response.headers["Content-Type"] == "image/jpeg"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


async def test_media_requires_authentication(hass):
    assert (await views.ChatAssistantCallMediaView(hass).get({}, "id")).status == 403
    assert (await views.ChatAssistantRingtoneView(hass).get({}, "id")).status == 403
    assert (await views.ChatAssistantCallMediaUploadView(hass).post({})).status == 403
    assert (await views.ChatAssistantRingtoneUploadView(hass).post({})).status == 403
    request = {"hass_user": Mock(is_admin=False)}
    download = views.ChatAssistantMessengerMediaView(hass)
    upload = views.ChatAssistantMessengerUploadView(hass)
    assert (await download.get(request, "test", "chat", "id")).status == 403
    assert (await upload.post(request, "test", "chat")).status == 403


async def test_messenger_download_headers(hass):
    request = {"hass_user": Mock(is_admin=True)}
    view = views.ChatAssistantMessengerMediaView(hass)
    assert (await view.get(request, "test", "chat", "/")).status == 404
    assert (await view.get(request, "test", "chat", "id")).status == 503
    with patch.object(views, "get_runtime_data") as runtime:
        hub = runtime.return_value.messenger_hub
        hub.async_get_media = AsyncMock(return_value=(b"html", "text/html"))
        response = await view.get(request, "test", "chat", "id")
    assert response.content_type == "application/octet-stream"
    assert response.headers["Content-Disposition"] == "attachment"


def _upload(mime="audio/ogg", **fields):
    request = Mock(content_type="multipart/form-data")
    request.get.return_value = Mock(is_admin=True, id="user")
    parts = [
        SimpleNamespace(name=k, text=AsyncMock(return_value=v))
        for k, v in fields.items()
    ]
    parts.append(
        SimpleNamespace(
            name="file",
            filename="test.ogg",
            headers={"Content-Type": mime},
            read=AsyncMock(return_value=b"data"),
        )
    )
    request.multipart = AsyncMock(
        return_value=SimpleNamespace(next=AsyncMock(side_effect=[*parts, None]))
    )
    return request


async def test_malformed_uploads(hass, monkeypatch, caplog):
    messenger = views.ChatAssistantMessengerUploadView(hass)
    call = views.ChatAssistantCallMediaUploadView(hass)
    tone = views.ChatAssistantRingtoneUploadView(hass)
    request = _upload()
    request.content_type = "text/plain"
    assert (await messenger.post(request, "test", "/")).status == 404
    assert (await messenger.post(request, "test", "chat")).status == 400
    assert (await tone.post(request)).status == 400
    request.content_type = "multipart/form-data"
    request.multipart.side_effect = ValueError

    async def loaded(request):
        # The target is looked up before the upload is read
        with patch.object(views, "get_runtime_data"):
            return await messenger.post(request, "test", "chat")

    assert (await loaded(request)).status == 400
    assert (await call.post(request)).status == 400
    assert (await tone.post(request)).status == 400
    assert (await loaded(_upload(reply_to="/"))).status == 400
    assert (await messenger.post(_upload(), "test", "chat")).status == 503
    assert (await call.post(_upload())).status == 503
    monkeypatch.setattr(views, "MESSENGER_UPLOAD_MAX_BYTES", 1)
    monkeypatch.setattr(call_media, "CALL_MEDIA_MAX_BYTES", 1)
    assert (await loaded(_upload())).status == 413
    assert "status=413 file_bytes=4" in caplog.text
    assert "mime=audio/ogg" in caplog.messages[-1]
    assert "test.ogg" not in caplog.text
    request = _upload("audio/mp4; private=secret")
    request.content_length = 123456
    part = await request.multipart.return_value.next()
    part.read.side_effect = views.web.HTTPRequestEntityTooLarge(1024, 123456)
    request.multipart.return_value.next.side_effect = [part]
    assert (await loaded(request)).status == 413
    assert "request_bytes=123456 mime=audio/mp4" in caplog.messages[-1]
    assert "secret" not in caplog.text
    assert (await call.post(_upload())).status == 413


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (HomeAssistantError, 400),
        (MessengerError, 400),
        (TimeoutError, 504),
        (RuntimeError, 502),
    ],
)
async def test_messenger_provider_errors(hass, error, status):
    view = views.ChatAssistantMessengerUploadView(hass)
    with patch.object(views, "get_runtime_data") as runtime:
        target = runtime.return_value.messenger_hub.get.return_value
        target.async_send_media = AsyncMock(side_effect=error("offline"))
        response = await view.post(_upload(caption=" note "), "test", "chat")
        assert response.status == status
        assert target.async_send_media.await_args.args[2] == "note"


async def test_upload_keeps_the_module_it_started_with(hass):
    """A module swapped while the upload is read does not get the file."""
    view = views.ChatAssistantMessengerUploadView(hass)
    with patch.object(views, "get_runtime_data") as runtime:
        hub = runtime.return_value.messenger_hub
        first, second = Mock(capabilities=set()), Mock(capabilities=set())
        first.async_send_media = AsyncMock(side_effect=MessengerError("stopped"))
        second.async_send_media = AsyncMock()
        hub.get.return_value = first
        request = _upload()
        reader = request.multipart.return_value
        parts = reader.next.side_effect

        async def swap():
            hub.get.return_value = second
            return next(parts)

        reader.next.side_effect = swap
        assert (await view.post(request, "test", "chat")).status == 400
        first.async_send_media.assert_awaited_once()
        second.async_send_media.assert_not_called()


async def test_upload_to_an_unknown_module_reads_nothing(hass):
    view = views.ChatAssistantMessengerUploadView(hass)
    with patch.object(views, "get_runtime_data") as runtime:
        runtime.return_value.messenger_hub.get.side_effect = MessengerError("gone")
        request = _upload()
        assert (await view.post(request, "test", "chat")).status == 400
        request.multipart.assert_not_called()


@pytest.mark.parametrize("capabilities", [set(), {"view_once"}])
async def test_view_once_document_rejected(hass, capabilities):
    view = views.ChatAssistantMessengerUploadView(hass)
    with patch.object(views, "get_runtime_data") as runtime:
        target = runtime.return_value.messenger_hub.get.return_value
        target.capabilities = capabilities
        response = await view.post(_upload("invalid", view_once="1"), "test", "chat")
        assert response.status == 400
        target.async_send_media.assert_not_called()


async def test_call_upload_checks_target_and_encryption(hass):
    view = views.ChatAssistantCallMediaUploadView(hass)
    with patch.object(views, "get_runtime_data") as runtime:
        manager = runtime.return_value.session_manager
        station = manager.get_station.return_value
        station.is_remote = False
        station.connection.user.id = "user"
        manager.can_direct_chat.return_value = False
        assert (await view.post(_upload(direct="1"))).status == 409
        manager.can_direct_chat.return_value = True
        assert (await view.post(_upload(direct="1"))).status == 400
        with patch.object(call_media, "save_media", side_effect=OSError):
            assert (await view.post(_upload())).status == 500


@pytest.mark.parametrize(("error", "status"), [(ValueError, 409), (OSError, 500)])
async def test_ringtone_storage_errors(hass, error, status):
    with patch.object(
        ringtones, "async_get_ringtones", new_callable=AsyncMock
    ) as store:
        store.return_value.async_add.side_effect = error("failed")
        response = await views.ChatAssistantRingtoneUploadView(hass).post(_upload())
    assert response.status == status
