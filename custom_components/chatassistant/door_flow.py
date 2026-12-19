"""Versioned, declarative door conversations. No executable actions."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from difflib import get_close_matches
import re
from typing import Any
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

CARRIERS = ["dhl", "dpd", "gls", "hermes", "ups", "amazon"]
HELP = [
    "nachnahme",
    "nachname",
    "nachnamen",
    "unterschrift",
    "postident",
    "zoll",
    "signature",
    "customs",
    "cash on delivery",
]
FRONT = [
    "vor der tür",
    "von der tür",
    "vor die tür",
    "von die tür",
    "vor tür",
    "von tür",
    "front door",
]
PARCEL = ["paket", "liefer", "hier", "parcel", "package", "delivery"]
YES = ["ja", "yes"]
NO = ["nein", "no"]
Flow = dict[str, Any]


def words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold().replace("ue", "ü")))


def matches(phrase: str, keyword: str) -> bool:
    """Match lab STT variants, keeping short acronyms on word boundaries."""
    key = words(keyword)
    if f" {key} " in f" {phrase} ":
        return True
    if key in CARRIERS and len(key) == 3:
        return f" {' '.join(key)} " in f" {phrase} "
    if (key in HELP or key in ("paket", "liefer")) and key.replace(
        " ", ""
    ) in phrase.replace(" ", ""):
        return True
    return (
        len(key) >= 5
        and " " not in key
        and bool(get_close_matches(key, phrase.split(), n=1, cutoff=0.82))
    )


def carriers(phrase: str) -> list[str]:
    return [key for key in CARRIERS if matches(phrase, key)]


def _match(step: Flow, answer: str) -> tuple[str | None, str, int | None]:
    """None requests a bounded retry. Yes/no requires an unambiguous answer."""
    phrase = words(answer)
    if not phrase:
        return None, "timeout", None
    for index, rule in enumerate(step.get("rules", [])):
        if any(matches(phrase, key) for key in rule["keywords"]):
            if (
                "ambiguous" in step
                and rule["keywords"] == CARRIERS
                and len(carriers(phrase)) != 1
            ):
                return step["ambiguous"], "ambiguous", index
            return rule["next"], "rule", index
    if step["expect"] == "yes_no":
        if phrase not in YES + NO:
            return None, "timeout", None
        key = "yes" if phrase in YES else "no"
        return step[key], key, None
    if step["expect"] == "choice":
        return None, "next", None
    return step["next"], "next", None


def route(step: Flow, answer: str) -> str | None:
    return _match(step, answer)[0]


def transition(
    step: Flow, answer: str, repeated: bool
) -> tuple[str | None, Flow]:
    """Keep the original match for indoor notifications, then resolve fallback."""
    match, reason, index = _match(step, answer)
    if words(answer) in ("stop", "stopp", "abbrechen", "cancel"):
        return match, {"reason": "stop", "target": None}
    if match is not None:
        return match, {"target": match, "reason": reason, "rule": index}
    if not repeated and step.get("retry"):
        return None, {"reason": "retry", "target": step["id"]}
    reason = "next" if answer and step["expect"] == "choice" else "timeout"
    return None, {"target": step[reason], "reason": reason}


def simulate(flow: Flow, current: str, answer: str, repeated: bool) -> Flow:
    """Traverse a validated draft without devices, events or live sensor data."""
    steps = {step["id"]: step for step in flow["steps"]}
    if current:
        if current not in steps or steps[current]["expect"] == "end":
            raise ValueError
        _, result = transition(steps[current], answer, repeated)
    else:
        result = {"target": flow["start"], "reason": "start"}
    while result["target"] and steps[result["target"]].get("requires_delivery"):
        result["blocked"] = True
        result["target"] = steps[result["target"]]["blocked"]
    return result


async def vocabulary(hass: HomeAssistant, language: str) -> dict[str, str]:
    strings = await async_get_translations(
        hass, language.split("-")[0], "common", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.common.dialog_"
    return {
        k.removeprefix(prefix): v for k, v in strings.items() if k.startswith(prefix)
    }


def valid_assistant(settings: Flow, pipelines: list[str]) -> bool:
    """Apply the same prerequisites in the options flow and card."""
    try:
        url = urlsplit(settings.get("url", ""))
        return bool(
            url.scheme in ("ws", "wss")
            and url.hostname
            and url.username is None
            and not url.query
            and not url.fragment
            and url.port != 0
            and settings.get("serial")
            and settings.get("pipeline") in pipelines
        )
    except ValueError:
        return False


async def default_flow(hass: HomeAssistant, settings: Flow) -> Flow:
    language = hass.config.language
    if settings.get("pipeline") and "assist_pipeline" in hass.config.components:
        from homeassistant.components.assist_pipeline import async_get_pipelines

        language = next(
            (
                p.language
                for p in async_get_pipelines(hass)
                if p.id == settings["pipeline"]
            ),
            language,
        )
    return standard(await vocabulary(hass, language))


def standard(t: dict[str, str]) -> Flow:
    def rule(keys: list[str], target: str) -> Flow:
        return {"keywords": keys, "next": target}

    def ask(key: str, target: str, *rules: Flow, late: bool = False) -> Flow:
        return {
            "id": key,
            "text": t[key],
            "expect": "text",
            "next": target,
            "rules": list(rules),
            "seconds": 12 if late else 10,
            "retry": "" if late else t["retry"],
            "timeout": "end",
        }

    help_rule = rule(HELP, "help")
    front = rule(FRONT, "liability")
    carrier = rule(CARRIERS, "signature")
    parcel = rule(PARCEL, "service")
    return deepcopy(
        {
            "schema": 1,
            "start": "who",
            "steps": [
                {
                    **ask("who", "whom", help_rule, front, carrier, parcel),
                    "ambiguous": "service",
                },
                {
                    **ask("whom", "wait", help_rule, front, carrier, parcel),
                    "ambiguous": "service",
                },
                {
                    **ask("service", "help", help_rule, front, carrier),
                    "ambiguous": "help",
                },
                {
                    "id": "signature",
                    "text": t["signature"],
                    "expect": "yes_no",
                    "seconds": 10,
                    "rules": [help_rule, front],
                    "yes": "help",
                    "no": "drop",
                    "timeout": "help",
                    "retry": "",
                },
                {
                    **ask(
                        "drop",
                        "help",
                        help_rule,
                        front,
                        rule(["danke", "thanks", "thank you"], "end"),
                        late=True,
                    ),
                    "requires_delivery": True,
                    "blocked": "help",
                },
                ask(
                    "liability",
                    "help",
                    help_rule,
                    rule(["danke", "thanks", "thank you"], "end"),
                    late=True,
                ),
                {"id": "wait", "text": t["wait"], "expect": "end", "decision": True},
                {"id": "help", "text": t["help"], "expect": "end"},
                {"id": "end", "text": t["end"], "expect": "end"},
            ],
        }
    )


class FlowError(ValueError):
    """Report only a field category and position, never private content."""

    def __init__(self, reason: str, index: int = 0) -> None:
        self.reason = reason
        self.index = index
        super().__init__(reason)


def _sentence(value: Any, limit: int = 300) -> None:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or re.search(r"[{}<>]|://|www\.|[\x00-\x1f]", value, re.IGNORECASE)
    ):
        raise FlowError("keyword" if limit == 60 else "sentence")


def validate(flow: Flow) -> None:
    """Require a bounded DAG with an explicit destination on every branch."""
    if (
        not isinstance(flow, dict)
        or set(flow) != {"schema", "steps", "start"}
        or type(flow["schema"]) is not int
        or flow["schema"] != 1
        or not isinstance(flow["steps"], list)
        or not 1 <= len(flow["steps"]) <= 40
    ):
        raise ValueError
    graph: dict[str, list[str]] = {}

    def add_step(step: Flow) -> None:
        if not isinstance(step, dict) or not step:
            raise ValueError
        key = step.get("id")
        if (
            not isinstance(key, str)
            or not re.fullmatch("[a-z][a-z0-9_]{0,39}", key)
            or key in graph
        ):
            raise ValueError
        edges: list[Any] = []
        graph[key] = edges
        _sentence(step.get("text"))
        kind = step.get("expect")
        allowed = {"id", "text", "expect"}
        if kind == "end":
            allowed.add("decision")
            if type(step.get("decision", False)) is not bool:
                raise ValueError
        else:
            allowed.update(
                ("seconds", "retry", "timeout", "requires_delivery", "blocked")
            )
            if type(step.get("seconds")) is not int or not 1 <= step["seconds"] <= 30:
                raise FlowError("seconds")
            if step.get("retry", "") != "":
                _sentence(step["retry"])
            edges.append(step.get("timeout"))
            if type(step.get("requires_delivery", False)) is not bool:
                raise ValueError
            if step.get("requires_delivery"):
                edges.append(step.get("blocked"))
            if "ambiguous" in step:
                allowed.add("ambiguous")
                edges.append(step["ambiguous"])
            if kind == "yes_no":
                allowed.update(("yes", "no"))
                edges.extend([step.get("yes"), step.get("no")])
            elif kind in ("text", "choice"):
                allowed.update(("next", "rules"))
                edges.append(step.get("next"))
            else:
                raise ValueError
            allowed.add("rules")
            rules = step.get("rules", [])
            if (
                not isinstance(rules, list)
                or len(rules) > 20
                or (kind == "choice" and not rules)
            ):
                raise FlowError("rules")
            for rule in rules:
                if not isinstance(rule, dict) or set(rule) != {"keywords", "next"}:
                    raise ValueError
                keys = rule["keywords"]
                if not isinstance(keys, list) or not 1 <= len(keys) <= 24:
                    raise FlowError("keyword")
                for term in keys:
                    _sentence(term, 60)
                    if not words(term):
                        raise FlowError("keyword")
                edges.append(rule["next"])
        if set(step) - allowed:
            raise ValueError

    for index, step in enumerate(flow["steps"]):
        try:
            add_step(step)
        except FlowError as error:
            error.index = index
            raise
        except ValueError:
            raise FlowError("step", index) from None
    positions = {key: i for i, key in enumerate(graph)}
    seen: set[str] = set()

    def walk(node: str, path: set[str], source: int = 0) -> None:
        if not isinstance(node, str) or node not in graph:
            raise FlowError("target", source)
        if node in path:
            raise FlowError("cycle", source)
        if node not in seen:
            for dest in graph[node]:
                walk(dest, path | {node}, positions[node])
            seen.add(node)

    walk(flow["start"], set())
    if seen != graph.keys():
        raise FlowError(
            "unreachable", next(i for k, i in positions.items() if k not in seen)
        )


class DoorFlows:
    """One private store for this single-entry integration, keyed by profile."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.store = Store[dict[str, Any]](
            hass, 1, f"{DOMAIN}.door_flows", private=True, atomic_writes=True
        )
        self.lock = asyncio.Lock()

    async def access(
        self,
        profile: str,
        default: Flow,
        action: str = "get",
        flow: Flow | None = None,
        revision: int | None = None,
    ) -> Flow:
        async with self.lock:
            data = await self.store.async_load() or {}
            record = data.get(profile, {})
            current = record.get("revision", 0)
            if action != "get":
                if revision is not None and revision != current:
                    raise ValueError
                record = {"revision": current + 1}
                if action == "set":
                    if flow is None:
                        raise ValueError
                    validate(flow)
                    record["flow"] = deepcopy(flow)
                await self.store.async_save({**data, profile: record})
            result = record.get("flow", default)
            validate(result)
            return {
                "revision": record.get("revision", 0),
                "custom": "flow" in record,
                "flow": deepcopy(result),
            }
