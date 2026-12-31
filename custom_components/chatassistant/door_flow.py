"""Versioned, declarative door conversations. No executable actions."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import dataclass
from difflib import get_close_matches
import re
from typing import Any
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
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
PARCEL = ["paket", "liefer", "parcel", "package", "delivery"]
# Whole answers only: a yes is a consent. Speech engines that detect the language
# themselves write a short German "Ja" as "Yeah" or "Ya".
YES = [
    "ja",
    "yes",
    "yeah",
    "yea",
    "ya",
    "jawohl",
    *(
        f"{yes} {more}"
        for yes in ("ja", "yeah", "ya")
        for more in ("bitte", "gern", "gerne", "klar", "bitte gern", "bitte gerne")
    ),
    "yes please",
    "yeah please",
]
NO = ["nein", "no"]
# Spelled out letters. None of these is part of an ordinary sentence.
SPELLED = {
    "dhl": ("de ha el", "dee ha el", "de ha ell", "dee ha ell"),
    "dpd": ("de pe de", "dee pe dee", "dee pee dee"),
    "gls": ("ge el es", "gee el es", "ge ell ess", "gee ell ess"),
    "ups": ("u pe es", "u pe ess", "uh pe es"),
}
# Misheard as a word that could also be a surname, see carriers().
MISHEARD = {"dhl": "dichl"}
Flow = dict[str, Any]


def words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold().replace("ue", "ü")))


_ENGLISH = re.compile(
    r"\b(?:english|englisch|hello|hiya|please|yes|no|thanks?|parcel|package|"
    r"delivery|signature|customs|courier|here|who|where|need|have|visiting|"
    r"looking|leave|delivering|door|friend|neighbou?r|understand|speak|you|"
    r"good|morning|evening|afternoon|my|help|postman|driver|i m|i am)\b"
)
_EN_REPEAT = re.compile(
    r"\b(?:what|again|repeat|sorry|pardon|excuse me|say that again|"
    r"(?:don t|dont|do not|didn t|didnt|did not) (?:understand|hear|catch))\b"
)
_DE_REPEAT = re.compile(
    r"\b(?:wie ?bit+e|noch ?(?:ein ?)?mal|wieder ?hol\w*|"
    r"nich(?:t|ts)? ?verstanden|entschuldigung)\b"
)


@dataclass
class Repetitions:
    """Track visitor requests independently of the ordinary timeout retry."""

    english: bool = False
    count: int = 0
    enabled: bool = True

    def request(self, answer: str) -> str | None:
        phrase = words(answer)
        english_request = _EN_REPEAT.search(phrase)
        if not self.english and (english_request or _ENGLISH.search(phrase)):
            self.english = True
            return "english"
        if (
            english_request
            or _DE_REPEAT.search(phrase)
            or phrase in ("was", "bitte", "bitte was", "hä", "wie war das")
            or get_close_matches(
                phrase,
                ("wie bitte", "entschuldigung", "wiederholen", "repeat"),
                n=1,
                cutoff=0.86,
            )
        ):
            return "repeat"
        return None

    def check(self, answer: str) -> str | None:
        if not self.enabled:
            return None
        reason = self.request(answer)
        if reason:
            if self.count >= 3:
                return "limit"
            self.count += 1
        return reason


def prompt(step: Flow, english: dict[str, str] | None, retry: bool = False) -> str:
    """Keep custom wording where available and only use known dialog keys."""
    field = "retry" if retry else "text"
    if english is None:
        return str(step[field])
    if step.get(f"{field}_en"):
        return str(step[f"{field}_en"])
    key = step["id"]
    if retry:
        return english["retry"]
    if step.get("expect") == "message":
        return english["message"]
    if key == "drop" and not step.get("requires_delivery"):
        return english["retry"]
    if key in (
        "who",
        "whom",
        "service",
        "signature",
        "drop",
        "liability",
        "wait",
        "help",
        "end",
        "consent",
        "record",
    ):
        return english[key]
    return english["end" if step["expect"] == "end" else "retry"]


MAX_NEXT_PROMPTS = 3


def next_prompts(
    flow: Flow,
    step: Flow | None,
    texts: dict[str, str],
    english: dict[str, str] | None,
    mailbox: bool,
    presence: bool,
) -> list[str]:
    """Rank direct answers and configured rules ahead of fallback paths."""
    steps = {item["id"]: item for item in flow["steps"]}
    language = english or texts
    candidates: list[str] = []
    seen: set[str] = set()

    def add(key: str) -> None:
        if key in seen or len(candidates) >= MAX_NEXT_PROMPTS:
            return
        seen.add(key)
        target = steps[key]
        if target["expect"] == "presence":
            # Only a prediction. The dialog rechecks presence before speaking.
            add(target["yes" if presence else "no"])
            return
        if target.get("requires_delivery"):
            add(target["blocked"])
        if target["expect"] == "message" and not mailbox:
            candidates.append(language["goodbye"])
        else:
            candidates.append(prompt(target, english))

    if step is None or "expect" not in step:
        # Stream setup or the question immediately after consent.
        add(flow["start"])
    elif step["expect"] in ("message", "record"):
        if step["expect"] == "message":
            candidates.append(language["record"])
        candidates.append(language["goodbye"])
    else:
        for edge in ("next", "yes", "no"):
            if edge in step:
                add(step[edge])
        for rule in step.get("rules", []):
            add(rule["next"])
        if step.get("retry"):
            candidates.append(prompt(step, english, True))
        for edge in ("ambiguous", "timeout"):
            if edge in step:
                add(step[edge])
    return list(dict.fromkeys(candidates))[:MAX_NEXT_PROMPTS]


def _misheard(phrase: str, key: str) -> bool:
    """Accept the garbled name alone or next to a word for a parcel."""
    name = MISHEARD.get(key, "")
    return bool(name) and (
        phrase == name
        or (name in phrase.split() and any(word in phrase for word in PARCEL))
    )


def matches(phrase: str, keyword: str) -> bool:
    """Match lab STT variants, keeping short acronyms on word boundaries."""
    key = words(keyword)
    if f" {key} " in f" {phrase} ":
        return True
    if key in CARRIERS and len(key) == 3:
        return any(
            f" {name} " in f" {phrase} "
            for name in (" ".join(key), *SPELLED.get(key, ()))
        ) or _misheard(phrase, key)
    if (key in HELP or key in ("paket", "liefer")) and key.replace(
        " ", ""
    ) in phrase.replace(" ", ""):
        return True
    return (
        len(key) >= 5
        and " " not in key
        and bool(get_close_matches(key, phrase.split(), n=1, cutoff=0.82))
    )


def carriers(phrase: str, *, certain: bool = False) -> list[str]:
    """Carriers in an answer. Only a certain one may clear a parcel drop-off."""
    return [
        key
        for key in CARRIERS
        if matches(phrase, key) and not (certain and phrase == MISHEARD.get(key))
    ]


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


def transition(step: Flow, answer: str, repeated: bool) -> tuple[str | None, Flow]:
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


def simulate(
    flow: Flow,
    current: str,
    answer: str,
    repeated: bool,
    *,
    presence: bool = True,
    count: int = 0,
    english: bool = False,
    translations: dict[str, str] | None = None,
) -> Flow:
    """Traverse a validated draft without devices, events or live sensor data."""
    steps = {step["id"]: step for step in flow["steps"]}
    state = Repetitions(english, count, flow.get("auto_repeat", True))
    if current:
        if current not in steps or steps[current]["expect"] in (
            "end",
            "presence",
            "message",
        ):
            raise ValueError
        reason = state.check(answer)
        if reason == "limit":
            fallback = "help" if presence else "message"
            help_step = steps.get(fallback, {})
            message = help_step.get("text", "")
            if state.english:
                message = (translations or {}).get(
                    fallback, help_step.get("text_en", message)
                )
            return {
                "reason": reason,
                "target": None,
                "english": state.english,
                "text": message,
            }
        if reason:
            result = {
                "reason": reason,
                "target": current,
                "count": state.count,
                "repeated": repeated,
            }
        else:
            _, result = transition(steps[current], answer, repeated)
            if result["reason"] == "retry" and count:
                result["count"] = count
    else:
        result = {"target": flow["start"], "reason": "start"}
    if result["reason"] not in ("repeat", "english", "retry"):
        while result["target"]:
            branch = steps[result["target"]]
            if branch["expect"] == "presence":
                result["target"] = branch["yes" if presence else "no"]
            elif branch.get("requires_delivery"):
                result["blocked"] = True
                result["target"] = branch["blocked"]
            else:
                break
    if state.english:
        result["english"] = True
    if result["target"] and (state.english or result["reason"] == "repeat"):
        step = steps[result["target"]]
        retry = bool(step.get("retry")) and bool(
            result.get("repeated", result["reason"] == "retry")
        )
        if state.english and translations is None:
            field = "retry" if retry else "text"
            result["text"] = step.get(f"{field}_en", step.get(field, ""))
        else:
            result["text"] = prompt(
                step, translations if state.english else None, retry
            )
    return result


async def vocabulary(hass: HomeAssistant, language: str) -> dict[str, str]:
    strings = await async_get_translations(
        hass, language.split("-")[0], "common", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.common.dialog_"
    return {
        k.removeprefix(prefix): v for k, v in strings.items() if k.startswith(prefix)
    }


def valid_url(settings: Flow) -> bool:
    """Accept the plain address of the Eufy server, without credentials."""
    try:
        url = urlsplit(settings.get("url", ""))
        return bool(
            url.scheme in ("ws", "wss")
            and url.hostname
            and url.username is None
            and not url.query
            and not url.fragment
            and url.port != 0
        )
    except ValueError:
        return False


def valid_assistant(
    settings: Flow,
    pipelines: list[str],
    hass: HomeAssistant | None = None,
) -> bool:
    """Apply the same prerequisites in the options flow and card."""
    if settings.get("pipeline") not in pipelines:
        return False
    if (
        settings.get("url")
        or settings.get("serial")
        or not settings.get("camera_entity")
    ):
        return bool(valid_url(settings) and settings.get("serial"))
    if not settings.get("audio_check_passed"):
        return False
    if hass is not None:
        from .door.audio.registry import capabilities_for

        caps = capabilities_for(hass, settings)
        return caps.can_hear and caps.can_speak
    return True


def flow_language(hass: HomeAssistant, settings: Flow) -> str:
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
    return language


async def default_flow(hass: HomeAssistant, settings: Flow) -> Flow:
    flow = standard(await vocabulary(hass, flow_language(hass, settings)))
    # Include the English prompts in drafts for device-free simulation.
    english = await vocabulary(hass, "en")
    for step in flow["steps"]:
        if step["expect"] == "presence":
            continue
        step["text_en"] = english[step["id"]]
        if step.get("retry"):
            step["retry_en"] = english["retry"]
    return flow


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
    flow = deepcopy(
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

    return migrate_presence(
        flow, {"id": "message", "expect": "message", "text": t["message"]}
    )


def migrate_presence(flow: Flow, message: Flow) -> Flow:
    """Guard legacy handoffs without changing custom prompts or stored revisions."""
    if any(s["expect"] == "presence" for s in flow["steps"]):
        return flow
    handoffs = [
        s["id"]
        for s in flow["steps"]
        if s["expect"] == "end" and (s["id"] in ("wait", "help") or s.get("decision"))
    ]
    if not handoffs:
        return flow
    flow = deepcopy(flow)
    used = {s["id"] for s in flow["steps"]}

    def unique(base: str) -> str:
        key = base
        suffix = 0
        while key in used:
            suffix += 1
            key = f"{base}_{suffix}"
        used.add(key)
        return key

    mailbox = unique("message")
    guards = {key: unique("presence") for key in handoffs}
    flow["start"] = guards.get(flow["start"], flow["start"])
    for step in flow["steps"]:
        for edge in ("next", "yes", "no", "timeout", "blocked", "ambiguous"):
            if isinstance(step.get(edge), str) and step[edge] in guards:
                step[edge] = guards[step[edge]]
        for rule in step.get("rules", []):
            if rule["next"] in guards:
                rule["next"] = guards[rule["next"]]
    for key, guard in guards.items():
        flow["steps"].append(
            {"id": guard, "expect": "presence", "yes": key, "no": mailbox}
        )
    flow["steps"].append({**message, "id": mailbox})
    return flow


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
        or set(flow) - {"auto_repeat"} != {"schema", "steps", "start"}
        or type(flow.get("auto_repeat", True)) is not bool
        or type(flow["schema"]) is not int
        or flow["schema"] != 1
        or not isinstance(flow["steps"], list)
        # Up to 40 original steps plus one guard per handoff and a mailbox.
        or not 1 <= len(flow["steps"]) <= 81
        or sum(
            isinstance(s, dict) and s.get("expect") not in ("presence", "message")
            for s in flow["steps"]
        )
        > 40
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
        kind = step.get("expect")
        if kind == "presence":
            if set(step) != {"id", "expect", "yes", "no"}:
                raise ValueError
            edges.extend([step["yes"], step["no"]])
            return
        _sentence(step.get("text"))
        allowed = {"id", "text", "text_en", "expect"}
        if "text_en" in step:
            _sentence(step["text_en"])
        if kind == "end":
            allowed.add("decision")
            if type(step.get("decision", False)) is not bool:
                raise ValueError
        elif kind != "message":
            allowed.update(
                (
                    "seconds",
                    "retry",
                    "retry_en",
                    "timeout",
                    "requires_delivery",
                    "blocked",
                )
            )
            if type(step.get("seconds")) is not int or not 1 <= step["seconds"] <= 30:
                raise FlowError("seconds")
            if step.get("retry", "") != "":
                _sentence(step["retry"])
            if "retry_en" in step:
                _sentence(step["retry_en"])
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
            try:
                data = await self.store.async_load()
            except (
                HomeAssistantError,
                NotImplementedError,
                KeyError,
                TypeError,
                ValueError,
            ):
                # Never overwrite an unreadable or unsupported store.
                if action != "get":
                    raise ValueError from None
                data = None
            if not isinstance(data, dict):
                data = {}
            record = data.get(profile)
            if not isinstance(record, dict):
                record = {}
            # Accept a bare schema-1 flow until the next explicit save.
            if "steps" in record and "flow" not in record:
                record = {"flow": record}
            current = record.get("revision", 0)
            if type(current) is not int or current < 0:
                current = 0
            if action != "get":
                if revision is not None and revision != current:
                    raise ValueError
                current += 1
                record = {"revision": current}
                if action == "set":
                    if flow is None:
                        raise ValueError
                    validate(flow)
                    record["flow"] = deepcopy(flow)
                await self.store.async_save({**data, profile: record})
            elif "flow" in record:
                try:
                    validate(record["flow"])
                except ValueError:
                    record = {"revision": current}
            result = record.get("flow", default)
            if "flow" not in record:
                validate(default)
            else:
                message = next(
                    (s for s in default["steps"] if s["expect"] == "message"), None
                )
                if message:
                    result = migrate_presence(result, message)
            return {
                "revision": current,
                "custom": "flow" in record,
                "flow": deepcopy(result),
            }
