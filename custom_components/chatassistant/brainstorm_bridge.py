"""Hand lists from a conversation over to Brainstorm (v2.61.0).

A conversation agent reads a protocol and suggests tasks, ideas, shopping
items and appointments, each with one of the existing Brainstorm categories,
a due date and a person. The user confirms which items Brainstorm stores.
"""

from __future__ import annotations

from datetime import datetime, time
import json
import logging
import re
from typing import Any, cast
from uuid import uuid4

import voluptuous as vol

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

BRAINSTORM = "brainstorm"
CONF_BRAINSTORM_AUTO = "brainstorm_auto_suggestions"
KINDS = ("task", "idea", "shopping", "appointment")
PRIORITIES = ("low", "medium", "high", "urgent")
MAX_ITEMS = 40
TEXT_MAX = 300
QUOTE_MAX = 200
_FALLBACK = "Inbox"
_KIND_HINTS = {"shopping": ("einkauf", "shopping"), "task": ("aufgabe", "task")}


def available(hass: HomeAssistant) -> bool:
    """Whether Brainstorm is installed and running."""
    return hass.services.has_service(BRAINSTORM, "add_idea")


def categories(hass: HomeAssistant) -> list[str]:
    """The Brainstorm categories, read from its overview sensor."""
    registry = er.async_get(hass)
    for entry in registry.entities.values():
        if entry.platform != BRAINSTORM or entry.domain != "sensor":
            continue
        state = hass.states.get(entry.entity_id)
        cats = state.attributes.get("categories") if state else None
        if isinstance(cats, list) and cats:
            return [str(c) for c in cats if str(c).strip()]
    return []


def persons(hass: HomeAssistant) -> list[dict[str, str]]:
    """People Home Assistant knows, for "who does it"."""
    return sorted(
        (
            {
                "entity_id": state.entity_id,
                "name": str(state.attributes.get("friendly_name") or state.entity_id),
            }
            for state in hass.states.async_all("person")
        ),
        key=lambda item: item["name"].lower(),
    )


async def async_open_ideas(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Open Brainstorm entries, to mark suggestions that already exist."""
    try:
        res = await hass.services.async_call(
            BRAINSTORM,
            "get_ideas",
            {"status": "active"},
            blocking=True,
            return_response=True,
        )
    except (HomeAssistantError, ValueError, vol.Invalid):
        _LOGGER.debug("Could not read Brainstorm ideas")
        return []
    ideas = res.get("ideas") if isinstance(res, dict) else None
    return [i for i in cast(list[object], ideas or []) if isinstance(i, dict)]


def _store(hass: HomeAssistant) -> Any:
    entries = hass.config_entries.async_loaded_entries(BRAINSTORM)
    return entries[0].runtime_data if available(hass) and entries else None


def privacy_enabled(hass: HomeAssistant) -> bool:
    """Whether Brainstorm keeps ideas out of the public overview sensor."""
    return getattr(_store(hass), "privacy_enabled", False)


def _active_item_keys(
    store: Any, user_id: str | None,
) -> set[tuple[str, str | datetime | None]]:
    """Compare only active notes Brainstorm would show to this account."""
    if not user_id or not callable(getattr(store, "visible_ideas", None)):
        return set()
    return {
        (
            _norm(str(idea.get("text") or "")),
            _due_key(_parse_due(idea.get("due"), stored=True)),
        )
        for idea in store.visible_ideas(user_id)
        if idea.get("status") == "active"
    }


def _private_categories(store: Any, user_id: str | None) -> list[str]:
    """Resolve categories where a JSON import will stay private to its owner."""
    if (
        not user_id
        or not getattr(store, "privacy_enabled", False)
        or not callable(getattr(store, "async_import_json", None))
        or not callable(getattr(store, "get_overview_attributes", None))
    ):
        return []
    overview = store.get_overview_attributes(user_id)
    shares = overview.get("category_shares")
    linked = overview.get("linked_lists")
    if not isinstance(shares, dict) or not isinstance(linked, dict):
        return []
    excluded = set(linked)
    if bring := overview.get("bring"):
        excluded.add(bring["category"])
    # Brainstorm's calendar sync can pick up timed imported ideas on startup.
    calendar = getattr(store, "calendar_sync", None)
    if calendar is not None and calendar.enabled:
        if calendar.options.get("calendar_entity"):
            return []
        excluded.update(calendar.options.get("calendar_categories") or {})
    return [
        cat for cat in overview.get("categories", [])
        if not shares.get(cat) and cat not in excluded
    ]


def review_items(
    hass: HomeAssistant, items: list[dict[str, Any]], user_id: str,
) -> dict[str, Any]:
    """Build the review for its viewer, replacing any persisted duplicate marks."""
    store = _store(hass)
    cats = _private_categories(store, user_id)
    existing = _active_item_keys(store, user_id)
    return {
        "items": [
            {
                **item,
                "category": item["category"] if item.get("category") in cats else "",
                "duplicate": (
                    _norm(str(item.get("text") or "")),
                    _due_key(_parse_due(item.get("due"))),
                ) in existing,
            }
            for item in items
        ],
        "categories": cats,
        "persons": persons(hass),
    }


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w ]+", " ", text.casefold()).split())


def _inbox(cats: list[str]) -> str:
    for cat in cats:
        if cat.casefold() == _FALLBACK.casefold():
            return cat
    return _FALLBACK


def _match_category(value: Any, cats: list[str], kind: str) -> tuple[str, bool]:
    """The category and whether the AI was sure; unsure ones go to the Inbox."""
    wanted = str(value or "").strip().casefold()
    for cat in cats:
        if cat.casefold() == wanted:
            return cat, cat != _inbox(cats)
    for cat in cats:
        if any(hint in cat.casefold() for hint in _KIND_HINTS.get(kind, ())):
            return cat, False
    return _inbox(cats), False


def _parse_due(value: Any, *, stored: bool = False) -> str | None:
    raw = str(value or "").strip()
    if not raw or raw.lower() in ("null", "none"):
        return None
    # A date alone stays a date (an all-day entry), not midnight
    try:
        moment = dt_util.parse_datetime(raw) if len(raw) > 10 else None
    except ValueError:
        return None
    if moment is not None:
        # Brainstorm's JSON import stores date-only values as naive midnight.
        if stored and moment.tzinfo is None and moment.time() == time.min:
            return moment.date().isoformat()
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=dt_util.get_default_time_zone())
        return moment.isoformat(timespec="minutes")
    day = dt_util.parse_date(raw[:10])
    return day.isoformat() if day else None


def _due_key(due: str | None) -> str | datetime | None:
    """Compare timed entries by instant and all-day entries by calendar date."""
    return datetime.fromisoformat(due) if due and "T" in due else due


def _match_person(value: Any, people: list[dict[str, str]]) -> str | None:
    wanted = str(value or "").strip().casefold()
    if not wanted:
        return None
    for person in people:
        name = person["name"].casefold()
        if wanted in (name, person["entity_id"]) or name.split(" ")[0] == wanted:
            return person["entity_id"]
    return None


def build_prompt(cats: list[str], people: list[dict[str, str]], now: datetime) -> str:
    """Ask for a JSON list only, with the real categories and people."""
    names = ", ".join(p["name"] for p in people) or "keine"
    return (
        "Lies das Gesprächsprotokoll und finde alles, was man festhalten sollte: "
        "Aufgaben (task), Ideen (idea), Einkäufe (shopping) und Termine "
        "(appointment). Nur Dinge, die wirklich besprochen wurden; nichts "
        "erfinden.\n"
        "Antworte ausschließlich mit einem JSON-Array, ohne Text davor oder "
        "danach. Jedes Element: "
        '{"text": kurz und eigenständig verständlich, "kind": task|idea|'
        'shopping|appointment, "category": genau eine dieser Kategorien: '
        f"{json.dumps(cats, ensure_ascii=False)}, "
        '"due": ISO-Datum oder Datum mit Uhrzeit (YYYY-MM-DD oder '
        'YYYY-MM-DDTHH:MM) oder null, "person": wer es erledigt (einer von: '
        f"{names}) oder null, "
        '"priority": low|medium|high|urgent oder null, "quote": der Satz aus '
        "dem Gespräch}.\n"
        f"Heute ist {now.strftime('%A, %Y-%m-%d %H:%M')}; rechne „morgen“, "
        "„Freitag“ usw. in Daten um. Bist du dir bei der Kategorie nicht "
        "sicher, setze category auf null. Jeder Einkaufsartikel ist ein "
        "eigenes Element. Gibt "
        "es nichts, antworte mit []."
    )


def _json_list(answer: str) -> list[Any]:
    start, end = answer.find("["), answer.rfind("]")
    if start == -1 or end <= start:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="ai_no_list")
    try:
        data = json.loads(answer[start : end + 1])
    except ValueError as err:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="ai_no_list") from err
    if not isinstance(data, list):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="ai_no_list")
    return data


def parse_items(
    answer: str,
    cats: list[str],
    people: list[dict[str, str]],
    open_ideas: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Turn the agent's JSON into clean suggestions; mark what already exists."""
    existing = [
        (_norm(str(i.get("text") or "")), str(i.get("category") or ""))
        for i in open_ideas
    ]
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str | datetime | None]] = set()
    for raw in _json_list(answer):
        if not isinstance(raw, dict):
            continue
        text = " ".join(str(raw.get("text") or "").split())[:TEXT_MAX]
        normalized = _norm(text)
        due = _parse_due(raw.get("due"))
        key = (normalized, _due_key(due))
        if not normalized or key in seen:
            continue
        seen.add(key)
        kind = str(raw.get("kind") or "").lower()
        kind = kind if kind in KINDS else "task"
        priority = str(raw.get("priority") or "").lower()
        category, sure = _match_category(raw.get("category"), cats, kind)
        duplicate = next(
            (
                cat
                for old, cat in existing
                if old and (
                    old == normalized
                    or (
                        len(normalized) >= 4 and (normalized in old or old in normalized)
                    )
                )
            ),
            None,
        )
        out.append(
            {
                "text": text,
                "kind": kind,
                "category": category,
                "unsure": not sure,
                "due": due,
                "assignee": _match_person(raw.get("person"), people),
                "priority": priority if priority in PRIORITIES else None,
                "quote": " ".join(str(raw.get("quote") or "").split())[:QUOTE_MAX],
                "duplicate": duplicate,
            }
        )
        if len(out) >= MAX_ITEMS:
            break
    return out


async def async_add_items(
    hass: HomeAssistant,
    items: list[dict[str, Any]],
    source: str,
    context: Context,
) -> tuple[set[int], set[int]]:
    """Import confirmed items directly, without publishing data on the event bus."""
    store = _store(hass)
    if store is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="brainstorm_missing"
        )
    import_ideas = getattr(store, "async_import_json", None)
    if not callable(import_ideas):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="brainstorm_private_import_unavailable",
        )

    if not store.privacy_enabled:
        # In shared mode Brainstorm publishes idea text on its overview sensor.
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="brainstorm_privacy_required"
        )

    # Read the live store while the caller holds the review lock. Brainstorm's
    # JSON import assigns the authenticated account as owner before it yields.
    existing = _active_item_keys(store, context.user_id)
    safe = _private_categories(store, context.user_id)
    cats = store.categories if safe else []
    people = {p["entity_id"] for p in persons(hass)}
    pending: dict[int, dict[str, Any]] = {}
    duplicates: set[int] = set()
    for index, item in enumerate(items):
        text = " ".join(str(item.get("text") or "").split())[:TEXT_MAX]
        if not text:
            continue
        due = _parse_due(item.get("due"))
        key = (_norm(text), _due_key(due))
        if key in existing:
            duplicates.add(index)
            continue
        existing.add(key)
        data = {"id": uuid4().hex, "text": text, "source": source[:80]}
        category = str(item.get("category") or "")
        category = category if category in cats else _inbox(cats)
        if category not in safe:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="brainstorm_private_category"
            )
        data["category"] = category
        if item.get("priority") in PRIORITIES:
            data["priority"] = item["priority"]
        if due:
            data["due"] = due
        if item.get("assignee") in people:
            data["assignee"] = item["assignee"]
        quote = " ".join(str(item.get("quote") or "").split())[:QUOTE_MAX]
        if quote:
            data["description"] = f"Aus dem Gespräch: „{quote}“"
        pending[index] = data
    if pending:
        try:
            await import_ideas(
                {"format": "brainstorm_hub", "ideas": list(pending.values())},
                context.user_id, set(), False,
            )
        except Exception:  # noqa: BLE001 - import errors can contain private text
            _LOGGER.debug("Could not import confirmed Brainstorm entries")
    # The import may have committed some items before reporting an error.
    added = {
        index for index, idea in pending.items() if store.get_idea(idea["id"])
    }
    return added, duplicates
