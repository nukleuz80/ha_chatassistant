"""Announce incoming calls on Echo devices through Alexa Media Player (v2.13.0)."""
from __future__ import annotations

from datetime import datetime, time as dt_time
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

ALEXA_NOTIFY_DOMAIN = "notify"
ALEXA_GENERIC_SERVICE = "alexa_media"
CONF_XPLORA_ANNOUNCE = "xplora_announce"
_MAX_TEXT = 300


class _SafeDict(dict[str, str]):
    """Leave unknown placeholders as they are instead of failing."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_text(template: str, values: dict[str, str]) -> str:
    """Fill {anrufer}, {ziel} and {art}; a broken template falls back to plain."""
    try:
        text = template.format_map(_SafeDict(values))
    except (ValueError, IndexError):
        text = template
    return " ".join(text.split())[:_MAX_TEXT]


def _parse_time(value: Any) -> dt_time | None:
    if not value:
        return None
    try:
        return dt_time.fromisoformat(str(value))
    except ValueError:
        return None


def in_quiet_time(start: Any, end: Any, now: datetime | None = None) -> bool:
    """True inside the quiet window; the window may run past midnight."""
    begin, finish = _parse_time(start), _parse_time(end)
    if begin is None or finish is None or begin == finish:
        return False
    current = (now or dt_util.now()).time()
    if begin < finish:
        return begin <= current < finish
    return current >= begin or current < finish


async def async_announce(
    hass: HomeAssistant,
    entities: list[str],
    message: str,
    *,
    private_message: bool = False,
) -> int:
    """Speak the message on the given Echo media players; returns how many got it."""
    if not entities or not message:
        return 0
    done = 0
    generic: list[str] = []
    for entity_id in entities:
        if not entity_id.startswith("media_player."):
            continue
        service = f"alexa_media_{entity_id.split('.', 1)[1]}"
        if hass.services.has_service(ALEXA_NOTIFY_DOMAIN, service):
            try:
                await hass.services.async_call(
                    ALEXA_NOTIFY_DOMAIN,
                    service,
                    {"message": message, "data": {"type": "announce"}},
                    blocking=private_message,
                )
                done += 1
            except Exception as err:  # noqa: BLE001 - a dead Echo must not break the call
                _LOGGER.warning(
                    "Echo announcement on %s failed: %s",
                    entity_id,
                    type(err).__name__ if private_message else err,
                )
        else:
            generic.append(entity_id)
    if generic and hass.services.has_service(ALEXA_NOTIFY_DOMAIN, ALEXA_GENERIC_SERVICE):
        try:
            await hass.services.async_call(
                ALEXA_NOTIFY_DOMAIN,
                ALEXA_GENERIC_SERVICE,
                {"message": message, "target": generic, "data": {"type": "announce"}},
                blocking=private_message,
            )
            done += len(generic)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "Echo announcement on %s failed: %s",
                generic,
                type(err).__name__ if private_message else err,
            )
    elif generic:
        _LOGGER.warning("Alexa Media Player not available for %s", generic)
    return done
