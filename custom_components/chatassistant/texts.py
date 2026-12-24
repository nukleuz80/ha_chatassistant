"""Backend texts and presets in the language of the home.

Pushes, announcements and stored presets are built in callbacks, so the texts
are loaded once at setup and then read from Home Assistant's cache.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.translation import (
    async_get_cached_translations,
    async_get_translations,
)

from .const import DOMAIN, LEGACY_AI_PROMPT

_LANGUAGES = ("en", "de")
_LEGACY = {"default_ai_prompt": (LEGACY_AI_PROMPT,)}


async def async_load_texts(hass: HomeAssistant) -> None:
    """Load both languages: stored presets are recognized in either one."""
    for language in _LANGUAGES:
        await async_get_translations(hass, language, "common", [DOMAIN])


def _language(hass: HomeAssistant) -> str:
    return "de" if hass.config.language.partition("-")[0] in ("de", "gsw") else "en"


def _lookup(hass: HomeAssistant, language: str, key: str) -> str:
    texts = async_get_cached_translations(hass, language, "common", DOMAIN)
    return texts.get(f"component.{DOMAIN}.common.{key}", key)


@callback
def home_text(hass: HomeAssistant, key: str, **values: object) -> str:
    """Return a text; without values, placeholders stay for the user to see."""
    found = _lookup(hass, _language(hass), key)
    return found.format(**values) if values else found


@callback
def preset(hass: HomeAssistant, key: str, stored: object) -> str:
    """Return the user's own text, or the preset in the language of the home.

    The options form saves an untouched preset as well. Such a value is still
    the preset, whatever language it was saved in.
    """
    own = str(stored or "").strip()
    presets = {_lookup(hass, language, key).strip() for language in _LANGUAGES}
    presets.update(old.strip() for old in _LEGACY.get(key, ()))
    return home_text(hass, key) if not own or own in presets else own
