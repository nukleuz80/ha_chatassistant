"""HTTP views of the dream jar post: upload and play a recording."""
from __future__ import annotations

from typing import cast

from aiohttp import BodyPartReader, web

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.http import HomeAssistantView

from .access import BABYPHONE, get_access
from .dream_post import JAR_ID_RE, MAX_BYTES, get_dream_post


def _allowed(hass: HomeAssistant, request: web.Request) -> bool:
    user = request.get("hass_user")
    return user is not None and get_access(hass).allows(user.id, BABYPHONE)


class DreamPostUploadView(HomeAssistantView):
    """Take a recording for a new, not yet released jar."""

    url = "/api/chatassistant/dream_post"
    name = "api:chatassistant:dream_post_upload"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        """Store the file; fields: file, dream, seconds."""
        if not _allowed(self.hass, request):
            return web.Response(status=403)
        if not request.content_type.startswith("multipart/"):
            return self.json_message("Expected multipart/form-data", status_code=400)
        data = b""
        mime = ""
        fields: dict[str, str] = {}
        try:
            reader = await request.multipart()
            while (raw_part := await reader.next()) is not None:
                part = cast(BodyPartReader, raw_part)
                if part.name == "file":
                    mime = part.headers.get("Content-Type") or ""
                    data = await part.read(decode=False)
                    if len(data) > MAX_BYTES:
                        return self.json_message("File too large", status_code=413)
                elif part.name in ("dream", "seconds"):
                    fields[part.name] = (await part.text())[:40]
            seconds = float(fields.get("seconds", ""))
        except ValueError:
            return self.json_message("Invalid upload", status_code=400)
        try:
            post = get_dream_post(self.hass)
            user = request["hass_user"]
            jar = await post.async_add(
                user.id, data, mime, fields.get("dream", ""), seconds
            )
            # A parent releases the own jar right away
            if not user.is_admin:
                await post.async_announce()
        except HomeAssistantError as err:
            return self.json_message(
                str(err),
                status_code=400 if isinstance(err, ServiceValidationError) else 500,
                message_code=err.translation_key,
            )
        return self.json(jar)


class DreamPostView(HomeAssistantView):
    """Play a recording: parents always, others once it is released."""

    url = "/api/chatassistant/dream_post/{jar_id}"
    name = "api:chatassistant:dream_post"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the view."""
        self.hass = hass

    async def get(self, request: web.Request, jar_id: str) -> web.StreamResponse:
        """Return the file, or 404 for a jar this user may not hear."""
        if not _allowed(self.hass, request):
            return web.Response(status=403)
        user = request["hass_user"]
        try:
            post = get_dream_post(self.hass)
        except HomeAssistantError:
            return web.Response(status=503)
        jar = post.get(jar_id) if JAR_ID_RE.match(jar_id) else None
        if jar is None or not post.may_see(jar, user.id, user.is_admin):
            return web.Response(status=404)
        path = post.path_for(jar)
        if not await self.hass.async_add_executor_job(path.is_file):
            return web.Response(status=404)
        return web.FileResponse(
            path,
            headers={
                "Content-Type": jar.mime,
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; sandbox",
            },
        )
