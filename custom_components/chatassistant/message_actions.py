"""Message menu stage 3: read aloud on an Echo, keep as a note, ask the AI (v2.53.0).

The card sends the plain text of one chat message. Messages are end-to-end
encrypted between cards, so the integration only sees a message when the
user picks one of these actions for it.
"""
from __future__ import annotations

import logging
from typing import Any, cast

from homeassistant.components.todo.const import TodoListEntityFeature
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from . import brainstorm_bridge
from .announce import async_announce
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

MESSAGE_TEXT_MAX = 4000
SPEAK_MAX = 450
TODO_SUMMARY_MAX = 200
AI_ACTIONS = ("summary", "translate", "reply")
MESSAGE_AI_PROMPTS: dict[str, str] = {
    "summary": "Fasse die folgende Chat-Nachricht in ein bis zwei Sätzen auf Deutsch zusammen.",
    "translate": (
        "Übersetze die folgende Chat-Nachricht ins Deutsche. Ist sie schon auf "
        "Deutsch, übersetze sie ins Englische."
    ),
    "reply": (
        "Schlage eine kurze, freundliche Antwort auf die folgende Chat-Nachricht "
        "vor, in derselben Sprache wie die Nachricht."
    ),
}
_BUILTIN_AGENTS = ("", "homeassistant", "conversation.home_assistant")


def echo_players(hass: HomeAssistant, configured: list[str]) -> list[dict[str, str]]:
    """Echo media players: from Alexa Media Player plus the configured ones."""
    ids: list[str] = [
        entry.entity_id
        for entry in er.async_get(hass).entities.values()
        if entry.platform == "alexa_media"
        and entry.domain == "media_player"
        and not entry.disabled_by
    ]
    ids += [eid for eid in configured if eid not in ids]
    out = []
    for eid in ids:
        state = hass.states.get(eid)
        if state is None:
            continue
        out.append({"entity_id": eid, "name": str(state.attributes.get("friendly_name") or eid)})
    return sorted(out, key=lambda item: item["name"].lower())


def todo_lists(hass: HomeAssistant) -> list[dict[str, str]]:
    """To-do lists that accept new items."""
    out = []
    for state in hass.states.async_all("todo"):
        features = int(state.attributes.get("supported_features") or 0)
        if not features & TodoListEntityFeature.CREATE_TODO_ITEM:
            continue
        out.append(
            {"entity_id": state.entity_id, "name": str(state.attributes.get("friendly_name") or state.entity_id)}
        )
    return sorted(out, key=lambda item: item["name"].lower())


def message_targets(hass: HomeAssistant, configured_echos: list[str], agent: str) -> dict[str, Any]:
    """What the card may offer in the message menu."""
    return {
        "echos": echo_players(hass, configured_echos),
        "todos": todo_lists(hass),
        "brainstorm": hass.services.has_service("brainstorm", "add_idea"),
        "brainstorm_categories": brainstorm_bridge.categories(hass),
        "ai": agent.strip() not in _BUILTIN_AGENTS,
        # Default assistant from the options, preselected in the card (D5)
        "agent": "" if agent.strip() in _BUILTIN_AGENTS else agent.strip(),
    }


async def async_speak(
    hass: HomeAssistant, entity_id: str, text: str, sender: str, configured: list[str]
) -> None:
    """Read one message aloud on one Echo."""
    if entity_id not in {item["entity_id"] for item in echo_players(hass, configured)}:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="echo_unknown")
    spoken = " ".join(text.split())
    if len(spoken) > SPEAK_MAX:
        spoken = spoken[:SPEAK_MAX].rsplit(" ", 1)[0] + " …"
    message = f"Nachricht von {sender}: {spoken}" if sender else spoken
    if not await async_announce(hass, [entity_id], message):
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="echo_refused")


async def async_save_note(
    hass: HomeAssistant,
    target: str,
    text: str,
    sender: str,
    context: Context | None,
    category: str = "",
) -> None:
    """Keep a message as a to-do item or a Brainstorm note."""
    clean = " ".join(text.split())
    if target == "brainstorm":
        if not hass.services.has_service("brainstorm", "add_idea"):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="brainstorm_missing")
        data: dict[str, Any] = {"text": clean}
        # Chosen or suggested category, only an existing one (v2.61.0)
        if category and category in brainstorm_bridge.categories(hass):
            data["category"] = category
        await hass.services.async_call(
            "brainstorm", "add_idea", data, blocking=True, context=context
        )
        return
    if target not in {item["entity_id"] for item in todo_lists(hass)}:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="todo_list_missing")
    data = {"item": clean[:TODO_SUMMARY_MAX]}
    extra = []
    if len(clean) > TODO_SUMMARY_MAX:
        extra.append(text)
    if sender:
        extra.append(f"Aus dem Chat mit {sender}")
    if extra:
        data["description"] = "\n\n".join(extra)
    try:
        await hass.services.async_call(
            "todo", "add_item", data, target={"entity_id": target}, blocking=True, context=context
        )
    except HomeAssistantError:
        if "description" not in data:
            raise
        # Lists without descriptions (e.g. shopping list) take only the item
        data.pop("description")
        await hass.services.async_call(
            "todo", "add_item", data, target={"entity_id": target}, blocking=True, context=context
        )


async def async_ask_ai(hass: HomeAssistant, agent: str, action: str, text: str) -> str:
    """Summarise, translate or suggest a reply for one message."""
    if agent.strip() in _BUILTIN_AGENTS:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="ai_agent_builtin"
        )
    res = await hass.services.async_call(
        "conversation",
        "process",
        {
            "agent_id": agent,
            "text": (
                f"{MESSAGE_AI_PROMPTS[action]}\n\nAntworte nur mit dem Ergebnis, ohne "
                f"Einleitung und ohne Rückfragen.\n\nNachricht:\n{text}"
            ),
        },
        blocking=True,
        return_response=True,
    )
    response = (
        cast(dict[str, Any], res.get("response", {})) if isinstance(res, dict) else {}
    )
    answer = str(response.get("speech", {}).get("plain", {}).get("speech", "")).strip()
    if response.get("response_type") == "error" or not answer:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="ai_agent_failed" if answer else "ai_agent_empty",
            translation_placeholders={"agent": agent},
        )
    return answer
