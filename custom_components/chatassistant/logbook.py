"""Logbook texts for ChatAssistant doorbell rings (v2.64.1, C9).

Every ring, test ring and phone push leaves a line in the logbook, so a ring
that showed nothing can be traced afterwards.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.logbook.const import (
    LOGBOOK_ENTRY_ENTITY_ID,
    LOGBOOK_ENTRY_MESSAGE,
    LOGBOOK_ENTRY_NAME,
)
from homeassistant.core import Event, HomeAssistant, callback

from .const import DOMAIN
from .doorbell import EVENT_DOORBELL

# The logbook has no translation hook for event texts; German or English.
_TEXTS = {
    "de": {
        "ring": "hat geklingelt – angezeigt auf {stations} offenen ChatAssistant-Seiten, Push an {push}",
        "test_ring": "Testklingeln – angezeigt auf {stations} offenen ChatAssistant-Seiten, Push an {push}",
        "nobody": "niemanden",
        "sent": "Push an {target} an Home Assistant übergeben",
        "failed": "Push an {target} fehlgeschlagen: {error}",
        "missing": "Push an {target} nicht möglich: Dienst notify.{target} fehlt",
        "unlock": "Tür öffnen angefordert",
        "test": " (Test)",
    },
    "en": {
        "ring": "rang – shown on {stations} open ChatAssistant pages, push to {push}",
        "test_ring": "test ring – shown on {stations} open ChatAssistant pages, push to {push}",
        "nobody": "nobody",
        "sent": "push to {target} handed to Home Assistant",
        "failed": "push to {target} failed: {error}",
        "missing": "push to {target} not possible: service notify.{target} is missing",
        "unlock": "door unlock requested",
        "test": " (test)",
    },
}


@callback
def async_describe_events(
    hass: HomeAssistant,
    async_describe_event: Callable[
        [str, str, Callable[[Event], dict[str, Any]]], None
    ],
) -> None:
    """Describe ChatAssistant doorbell events for the logbook."""

    @callback
    def describe(event: Event) -> dict[str, Any]:
        texts = _TEXTS["de" if hass.config.language.startswith("de") else "en"]
        data = event.data
        action = str(data.get("action") or "")
        name = str(data.get("profile_name") or "ChatAssistant")
        if action in ("ring", "test_ring"):
            push = ", ".join(data.get("push_targets") or []) or texts["nobody"]
            message = texts[action].format(stations=data.get("stations", 0), push=push)
        elif action == "push":
            key = str(data.get("result") or "sent")
            message = texts.get(key, texts["sent"]).format(
                target=data.get("target", ""), error=data.get("error", "")
            )
            if data.get("test"):
                message += texts["test"]
        elif action == "unlock":
            message = texts["unlock"]
        else:
            message = action
        entry: dict[str, Any] = {
            LOGBOOK_ENTRY_NAME: name,
            LOGBOOK_ENTRY_MESSAGE: message,
        }
        if data.get("ring_entity"):
            entry[LOGBOOK_ENTRY_ENTITY_ID] = data["ring_entity"]
        return entry

    async_describe_event(DOMAIN, EVENT_DOORBELL, describe)
