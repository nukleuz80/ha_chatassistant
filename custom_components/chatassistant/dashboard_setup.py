"""Put the card on a dashboard or an own sidebar page (v2.54.0).

Asked at the end of the installation and offered again in the options.
Only dashboards edited in the UI (storage mode) are touched; YAML dashboards
and the auto-generated overview stay as they are.
"""
from __future__ import annotations

import json
import logging
from typing import Any
from urllib.parse import quote

from homeassistant.components import frontend, panel_custom
from homeassistant.components.lovelace.const import LOVELACE_DATA, ConfigNotFound
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .texts import home_text

_LOGGER = logging.getLogger(__name__)

CARD_TYPE = "custom:chatassistant-card"
# Own address, so a dashboard the user named "chatassistant" stays untouched
# (v2.54.0 used "chatassistant" and removed such dashboards, fixed in v2.55.2)
PANEL_URL_PATH = "chatassistant-app"
PANEL_ELEMENT = "chatassistant-panel"
DEFAULT_DASHBOARD_KEY = "__default__"


def _dashboards(hass: HomeAssistant) -> dict[str | None, Any]:
    data = hass.data.get(LOVELACE_DATA)
    return dict(data.dashboards) if data is not None else {}


def _key(url_path: str | None) -> str:
    return url_path or DEFAULT_DASHBOARD_KEY


def _lookup(hass: HomeAssistant, key: str) -> Any:
    url_path = None if key == DEFAULT_DASHBOARD_KEY else key
    return _dashboards(hass).get(url_path)


async def async_list_dashboards(hass: HomeAssistant) -> dict[str, str]:
    """Dashboards the card can go into: key → title."""
    out: dict[str, str] = {}
    for url_path, dash in _dashboards(hass).items():
        if url_path == PANEL_URL_PATH or getattr(dash, "mode", "") != "storage":
            continue
        try:
            config = await dash.async_load(False)
        except ConfigNotFound:
            continue  # auto-generated: nothing stored to add to
        except HomeAssistantError as err:
            _LOGGER.debug("Dashboard %s not readable: %s", url_path, err)
            continue
        if not isinstance(config, dict) or "strategy" in config or not config.get("views"):
            continue
        item = getattr(dash, "config", None) or {}
        title = item.get("title") or config.get("title") or (url_path or home_text(hass, "dashboard_overview"))
        out[_key(url_path)] = str(title)
    return dict(sorted(out.items(), key=lambda kv: kv[1].lower()))


async def _load(hass: HomeAssistant, key: str) -> tuple[Any, dict[str, Any]]:
    dash = _lookup(hass, key)
    if dash is None or getattr(dash, "mode", "") != "storage":
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="dashboard_gone",
        )
    try:
        config = await dash.async_load(False)
    except ConfigNotFound as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="dashboard_gone",
        ) from err
    if not isinstance(config, dict) or not isinstance(config.get("views"), list):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="dashboard_gone",
        )
    return dash, config


async def async_list_views(hass: HomeAssistant, key: str) -> dict[str, str]:
    """Views of one dashboard that can take a card: index → title."""
    _dash, config = await _load(hass, key)
    out: dict[str, str] = {}
    for index, view in enumerate(config["views"]):
        if not isinstance(view, dict) or "strategy" in view:
            continue
        title = view.get("title") or view.get("path") or f"Ansicht {index + 1}"
        out[str(index)] = str(title)
    return out


def _has_card(view: dict[str, Any]) -> bool:
    return f'"{CARD_TYPE}"' in json.dumps(view)


async def async_card_path(hass: HomeAssistant) -> str | None:
    """Find a registered sidebar page or a dashboard view with the card."""
    panel = hass.data.get(frontend.DATA_PANELS, {}).get(PANEL_URL_PATH)
    if _is_own_panel(panel):
        return f"/{PANEL_URL_PATH}"
    for path, dashboard in _dashboards(hass).items():
        try:
            config = await dashboard.async_load(False)
        except (ConfigNotFound, HomeAssistantError):
            continue
        if not isinstance(config, dict):
            continue
        for index, view in enumerate(config.get("views") or []):
            if isinstance(view, dict) and _has_card(view):
                view_path = quote(str(view.get("path") or index), safe="")
                return f"/{quote(path or 'lovelace', safe='')}/{view_path}"
    return None


async def async_add_card(hass: HomeAssistant, key: str, view_index: int) -> None:
    """Add the card at the top of the view; raises with a reason key."""
    dash, config = await _load(hass, key)
    views = config["views"]
    if not 0 <= view_index < len(views) or not isinstance(views[view_index], dict):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="view_gone",
        )
    view = views[view_index]
    if _has_card(view):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="card_exists",
        )
    card: dict[str, Any] = {"type": CARD_TYPE}
    if view.get("type") == "sections" or "sections" in view:
        view.setdefault("sections", []).insert(0, {"type": "grid", "cards": [card]})
    elif view.get("type") == "panel":
        if view.get("cards"):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="panel_full",
            )
        view["cards"] = [{**card, "layout": "panel"}]
    else:
        view.setdefault("cards", []).insert(0, card)
    await dash.async_save(config)


async def async_sync_panel(hass: HomeAssistant, enabled: bool, module_url: str) -> None:
    """Show or hide the own sidebar page with the card."""
    panel = hass.data.get(frontend.DATA_PANELS, {}).get(PANEL_URL_PATH)
    registered = panel is not None
    if enabled and not registered:
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name=PANEL_ELEMENT,
            sidebar_title="ChatAssistant",
            sidebar_icon="mdi:chat-processing",
            module_url=module_url,
            require_admin=False,
            config={},
        )
    elif not enabled and registered and _is_own_panel(panel):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)


def _is_own_panel(panel: Any) -> bool:
    """True only for the panel this integration registered, never a dashboard."""
    config = getattr(panel, "config", None) or {}
    custom = config.get("_panel_custom") or {}
    return (
        getattr(panel, "component_name", "") == "custom"
        and custom.get("name") == PANEL_ELEMENT
    )
