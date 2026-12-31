"""Address of the WAHA or Signal app installed next to Home Assistant.

A local app (slug ``local_waha``) answers at ``local-waha``. Installed from a
repository, its slug starts with the hash of that repository, for example
``076e33d1_waha``, and so does its hostname. The proposed default then never
resolves, so the options form proposes the hostname of the installed app.
"""

from __future__ import annotations

import logging
from typing import Final
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant
from homeassistant.helpers.hassio import is_hassio

from .const import DEFAULT_SIGNAL_URL, DEFAULT_WAHA_URL

_LOGGER = logging.getLogger(__name__)

APP_WAHA: Final = "waha"
APP_SIGNAL: Final = "signal"
_DEFAULTS: Final = {APP_WAHA: DEFAULT_WAHA_URL, APP_SIGNAL: DEFAULT_SIGNAL_URL}


async def _installed_apps(hass: HomeAssistant, app: str) -> list[tuple[str, bool]]:
    """Slugs of the installed apps of this kind, and whether each one runs."""
    if not is_hassio(hass) or "hassio" not in hass.config.components:
        return []
    # Imported here: the Supervisor integration exists only on HA OS and Supervised.
    from homeassistant.components.hassio import get_supervisor_client

    try:
        addons = await get_supervisor_client(hass).addons.list()
    except Exception as err:  # noqa: BLE001 - optional: the form keeps the default
        _LOGGER.debug("Installed apps not readable: %s", err)
        return []
    found: list[tuple[str, bool]] = []
    for addon in addons:
        slug = str(addon.slug)
        if slug == app or slug.endswith(f"_{app}"):
            found.append((slug, str(addon.state).lower().endswith("started")))
    return found


async def async_app_url(hass: HomeAssistant, app: str, saved: object) -> str:
    """The address to propose in the form: a saved one always stays.

    Only the old default is replaced, and only when the app is installed from a
    repository and no local app of that name exists.
    """
    default = _DEFAULTS[app]
    current = str(saved or "").strip().rstrip("/")
    if current and current != default:
        return current
    found = await _installed_apps(hass, app)
    if not found or any(slug == f"local_{app}" for slug, _ in found):
        return current or default
    # A running app first, then by name, so the choice does not change on reload.
    slug = min(found, key=lambda item: (not item[1], item[0]))[0]
    port = urlsplit(default).port
    return f"http://{slug.replace('_', '-')}:{port}"
