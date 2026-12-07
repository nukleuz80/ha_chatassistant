"""Error texts in the language of the home for the card (D7, 07.12.2026)."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN


async def async_error_text(hass: HomeAssistant, err: HomeAssistantError) -> str:
    """Return the error message in the configured language.

    str(err) of a translated error is always English; the card shows the
    message as it comes, so it is looked up in hass.config.language here.
    """
    if err.translation_domain != DOMAIN or not err.translation_key:
        return str(err)
    key = f"component.{DOMAIN}.exceptions.{err.translation_key}.message"
    texts = await async_get_translations(hass, hass.config.language, "exceptions", [DOMAIN])
    message = texts.get(key)
    if not message:
        return str(err)
    try:
        return message.format(**(err.translation_placeholders or {}))
    except (KeyError, IndexError):
        return message
