"""Evaluate transcripts of any length without silently dropping text."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
import re

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .const import DOMAIN
from .texts import home_text
from .transcripts import async_analyze_transcript

# Characters per request, and requests per evaluation (one more merges the results)
TRANSCRIPT_PART_MAX = 20_000
TRANSCRIPT_MAX_PARTS = 10

_SPEAKER = re.compile(r"(?:\[[^\]\n]{1,20}\] )?[^:\n]{1,80}: ")
_CLOCK = re.compile(r"^\[(\d{2}:\d{2}):\d{2}\]", re.MULTILINE)
_AGENT_APOLOGY = "Sorry, I had a problem"


def _short_lines(text: str, limit: int) -> Iterator[str]:
    """Yield lines that fit; a longer one repeats its speaker in every piece."""
    for line in text.split("\n"):
        if len(line) <= limit:
            yield line
            continue
        match = _SPEAKER.match(line)
        speaker = match.group() if match and match.end() < limit // 2 else ""
        rest = line[len(speaker) :]
        room = limit - len(speaker)
        while len(rest) > room:
            cut = rest.rfind(" ", room // 2, room) + 1 or room
            yield speaker + rest[:cut]
            rest = rest[cut:]
        if rest:
            yield speaker + rest


def split_transcript(text: str, limit: int = TRANSCRIPT_PART_MAX) -> list[str]:
    """Split between lines, keeping the order and every spoken word."""
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    lines: list[str] = []
    size = 0
    for line in _short_lines(text, limit):
        if lines and size + len(line) + 1 > limit:
            parts.append("\n".join(lines))
            lines, size = [], 0
        size += len(line) + bool(lines)
        lines.append(line)
    parts.append("\n".join(lines))
    return [part for part in parts if part.strip()]


@dataclass(slots=True)
class Evaluation:
    """The answers per part, and which parts are missing for which reason."""

    parts: list[str]
    answers: dict[int, str] = field(default_factory=dict)
    failed: list[int] = field(default_factory=list)
    skipped: list[int] = field(default_factory=list)

    def note(self, hass: HomeAssistant) -> str:
        """Tell the reader what was not evaluated; empty if nothing is missing."""
        return "\n".join(
            home_text(
                hass,
                key,
                missing=len(missing),
                total=len(self.parts),
                times=self._times(missing),
            )
            for key, missing in (
                ("ai_parts_skipped", self.skipped),
                ("ai_parts_failed", self.failed),
            )
            if missing
        )

    def _times(self, missing: list[int]) -> str:
        ranges: list[tuple[int, str, str]] = []
        for index in sorted(missing):
            clock = _CLOCK.findall(self.parts[index])
            if not clock:
                continue
            if ranges and ranges[-1][0] == index - 1:
                ranges[-1] = (index, ranges[-1][1], clock[-1])
            else:
                ranges.append((index, clock[0], clock[-1]))
        listed = ", ".join(f"{start}–{end}" for _, start, end in ranges)
        return f" ({listed})" if listed else ""


async def async_evaluate_parts(
    hass: HomeAssistant,
    agent_id: str,
    transcript: str,
    build: Callable[[str], str],
    *,
    require_answer: bool = True,
) -> Evaluation:
    """Ask about every part in order; a short transcript is one plain request."""
    result = Evaluation(split_transcript(transcript, TRANSCRIPT_PART_MAX))
    total = len(result.parts)
    if total == 1:
        result.answers[0] = await async_analyze_transcript(
            hass, agent_id, build(transcript), Context(), require_answer=require_answer
        )
        return result

    # Beyond the limit the end stays in: that is where calls are concluded
    if total > TRANSCRIPT_MAX_PARTS:
        result.skipped = list(range(TRANSCRIPT_MAX_PARTS - 1, total - 1))
    failure: HomeAssistantError | None = None
    for index, part in enumerate(result.parts):
        if index in result.skipped:
            continue
        note = home_text(hass, "ai_part_note", part=index + 1, total=total)
        try:
            result.answers[index] = await _async_ask(
                hass, agent_id, build(f"{note}\n\n{part}")
            )
        except ServiceValidationError:
            # The assistant itself cannot be used, so no other part can work
            raise
        except HomeAssistantError as err:
            failure = err
            result.failed.append(index)
    if failure is not None and not result.answers:
        raise failure
    return result


async def async_evaluate_transcript(
    hass: HomeAssistant,
    agent_id: str,
    transcript: str,
    build: Callable[[str], str],
    *,
    merge: bool = True,
    require_answer: bool = True,
) -> str:
    """Return one answer for the whole transcript, led by a note if parts are missing."""
    result = await async_evaluate_parts(
        hass, agent_id, transcript, build, require_answer=require_answer
    )
    if len(result.parts) == 1:
        return result.answers[0].strip() if require_answer else result.answers[0]

    notes = [result.note(hass)]
    if len(result.answers) == 1 or not merge:
        answer = "\n".join(result.answers.values())
    else:
        answer = "\n\n".join(
            home_text(hass, "ai_part_title", part=index + 1, total=len(result.parts))
            + f"\n{text}"
            for index, text in result.answers.items()
        )
        try:
            if len(answer) > TRANSCRIPT_PART_MAX:
                raise HomeAssistantError
            answer = await _async_ask(
                hass,
                agent_id,
                build(f"{home_text(hass, 'ai_merge_note')}\n\n{answer}"),
            )
        except HomeAssistantError:
            # The single results are still complete, so show those
            notes.append(home_text(hass, "ai_parts_unmerged"))
    note = "\n".join(filter(None, notes))
    return f"{note}\n\n{answer}" if note else answer


async def _async_ask(hass: HomeAssistant, agent_id: str, text: str) -> str:
    answer = await async_analyze_transcript(
        hass, agent_id, text, Context(), require_answer=True
    )
    if answer.startswith(_AGENT_APOLOGY):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="ai_analysis_failed",
            translation_placeholders={"agent": agent_id},
        )
    return answer.strip()
