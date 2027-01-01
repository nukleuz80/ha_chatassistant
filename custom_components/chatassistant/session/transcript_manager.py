"""Live call/phone transcription, AI brainstorm suggestions, and transcript persistence."""

from __future__ import annotations

from collections.abc import Callable
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .. import brainstorm_bridge
from ..const import DOMAIN, REMOTE_STATION_PREFIX, STATUS_CONNECTED
from ..long_transcripts import async_evaluate_parts, async_evaluate_transcript
from ..telephony import ECHO_TEST, clean_number
from ..texts import home_text
from ..transcript_index import PREVIEW_LINES
from ..transcripts import (
    format_transcript,
    get_transcript_agent,
    save_transcript,
    transcript_agent_supported,
)
from ..vocabulary import vocabulary_request

if TYPE_CHECKING:
    from ..session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)
REMOTE_PARTNER_ID = f"{REMOTE_STATION_PREFIX}partner"
DISCONNECT_GRACE_SECONDS = 30.0
HELD_EVENT_SECONDS = 60.0
HELD_EVENT_MAX = 200
_RENEGOTIATE_TYPES = ("offer", "answer")
_RENEGOTIATE_MAX_SDP = 32_000


class TranscriptCoordinator:
    """Live call/phone transcription, AI brainstorm suggestions, and transcript persistence."""

    def __init__(self, mgr: SessionManager) -> None:
        """Bind coordinator to the owning SessionManager."""
        self._mgr = mgr

    def current_transcript(self, station_id: str) -> list[dict[str, Any]] | None:
        """Return the lines of the call a station is in so far, or None."""
        station = self._mgr.get_station(station_id)
        if station is None or not self._mgr._in_call(station_id):
            return None
        key = self._mgr._transcript_key(station_id, station.current_peer_id or "all")
        return [dict(entry) for entry in self._mgr._session_transcripts.get(key, [])]

    async def async_process_transcript(
        self,
        transcript: str,
        action: str,
        prompt: str = "",
        agent_id: str = "",
        keywords: str = "",
    ) -> str:
        """Let a conversation agent work on a transcript and return its answer.

        Keywords belong to the caller alone: they only go into this request and
        are neither stored nor logged.
        """
        if not transcript.strip():
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="transcript_empty")
        if action == "custom":
            task = prompt.strip()
            if not task:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="prompt_missing")
        else:
            task = home_text(self._mgr.hass, f"ai_call_{action}")
        if keywords.strip():
            hint = home_text(
                self._mgr.hass, "ai_call_keywords", keywords=keywords.strip()
            )
            task = f"{task}\n\n{hint}"
        return await async_evaluate_transcript(
            self._mgr.hass,
            agent_id.strip() or self._mgr.conversation_agent,
            transcript,
            self._request(task),
            # A translation is already complete once its parts are in order
            merge=action != "translate",
        )

    def _request(self, task: str) -> Callable[[str], str]:
        """Build the request for one part, with the names it should spell right."""

        def build(transcript: str) -> str:
            return home_text(
                self._mgr.hass, "ai_call_wrapper", task=task, transcript=transcript
            )

        return vocabulary_request(self._mgr.hass, self._mgr.ai_vocabulary, build)

    async def async_brainstorm_extract(
        self, transcript: str, agent_id: str = ""
    ) -> dict[str, Any]:
        """Suggestions for Brainstorm from a protocol (v2.61.0)."""
        if not brainstorm_bridge.available(self._mgr.hass):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="brainstorm_missing")
        if not transcript.strip():
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="transcript_empty")
        cats = brainstorm_bridge.categories(self._mgr.hass)
        people = brainstorm_bridge.persons(self._mgr.hass)
        prompt = brainstorm_bridge.build_prompt(
            self._mgr.hass, cats, people, dt_util.now()
        )
        result = await async_evaluate_parts(
            self._mgr.hass,
            agent_id.strip() or self._mgr.conversation_agent,
            transcript,
            self._request(prompt),
        )
        found: list[Any] = []
        unreadable: HomeAssistantError | None = None
        for index, answer in list(result.answers.items()):
            try:
                found += brainstorm_bridge.json_list(answer)
            except HomeAssistantError as err:
                unreadable = err
                del result.answers[index]
                result.failed.append(index)
        if unreadable is not None and not result.answers:
            raise unreadable
        items = brainstorm_bridge.parse_items(found, cats, people, [])
        notes = [result.note(self._mgr.hass)]
        if len(items) == brainstorm_bridge.MAX_ITEMS < len(found):
            notes.append(
                home_text(
                    self._mgr.hass, "ai_items_limit", count=brainstorm_bridge.MAX_ITEMS
                )
            )
        return {
            "items": items,
            "categories": cats,
            "persons": people,
            "incomplete": "\n".join(filter(None, notes)),
        }

    async def _async_suggest_brainstorm(
        self, filename: str, text: str, station_ids: set[str],
        participant_users: set[str],
    ) -> None:
        """Analyze a saved transcript once and publish only its proposal count."""
        try:
            agent_id = self._mgr.conversation_agent
            if (
                not self._mgr.brainstorm_auto_suggestions
                or not brainstorm_bridge.privacy_enabled(self._mgr.hass)
                or not transcript_agent_supported(
                    get_transcript_agent(self._mgr.hass, agent_id)
                )
                or not await self._mgr.transcript_index.async_start_suggestions(filename)
            ):
                return
            data = await self._mgr.async_brainstorm_extract(text, agent_id)
            proposals = [
                {**item, "suggestion_id": index}
                for index, item in enumerate(data["items"])
            ]
            note = data["incomplete"]
            if not (proposals or note) or not self._mgr.brainstorm_auto_suggestions:
                return
            if await self._mgr.transcript_index.async_set_suggestions(
                filename, proposals, note=note
            ) is None:
                return
            for station_id in station_ids:
                station = self._mgr.get_station(station_id)
                if station is not None and station.user_id in participant_users:
                    self._mgr.send_to_station(
                        station_id, {"event_type": "transcript_suggestions"}
                    )
            if proposals:
                await self._mgr.push.async_transcript_suggestions(
                    filename, len(proposals), participant_users
                )
        except Exception:  # noqa: BLE001 - errors can include the private transcript
            _LOGGER.debug("Could not prepare automatic Brainstorm suggestions")

    def _transcript_key(self, sender_id: str, target_id: str) -> str:
        """Where a line of a call belongs: the pair, or the whole conference."""
        station = self._mgr.get_station(sender_id)
        if station and station.conference_id:
            return f"conf:{station.conference_id}"
        if (
            target_id == "all"
            and station
            and station.current_peer_id not in (None, "all")
        ):
            # Ring-all call that someone picked up: file it under that pair
            target_id = station.current_peer_id
        return self._mgr._get_pair_key(sender_id, target_id)

    def _transcript_users(self, station_ids: set[str]) -> set[str]:
        """Snapshot local participant accounts before stations can disappear."""
        return {
            station.user_id
            for sid in station_ids
            if (station := self._mgr.get_station(sid))
            and not station.is_remote
            and station.user_id
        }

    def _transcript_analysis_allowed(self, key: str, participants: set[str]) -> bool:
        consent = self._mgr._transcript_consents.get(key)
        return bool(consent and participants <= consent[1])

    @callback
    def _finish_transcript(
        self,
        key: str,
        station_ids: set[str],
        peer_name: str,
        title: str,
        *,
        participant_users: set[str] | None = None,
        analysis_allowed: bool | None = None,
    ) -> None:
        """Hand over what was said in a finished call: file, stations, summary."""
        if analysis_allowed is None:
            analysis_allowed = (
                not key.startswith("conf:")
                and self._mgr._transcript_analysis_allowed(key, station_ids)
            )
        self._mgr._transcript_consents.pop(key, None)
        entries = self._mgr._session_transcripts.pop(key, [])
        if not entries:
            return
        if self._mgr.ai_summary_enabled and analysis_allowed:
            full_transcript = "\n".join(
                f"{entry['sender']}: {entry['text']}" for entry in entries
            )
            self._mgr.hass.async_create_task(
                self._mgr.async_generate_call_summary(
                    full_transcript,
                    peer_name,
                    set(station_ids),
                    is_conference=key.startswith("conf:"),
                )
            )
        if self._mgr.save_transcripts:
            self._mgr.hass.async_create_task(
                self._mgr._async_save_transcript(
                    entries,
                    station_ids,
                    peer_name,
                    title,
                    participant_users if participant_users is not None
                    else self._mgr._transcript_users(station_ids),
                    analysis_allowed=analysis_allowed,
                    is_conference=key.startswith("conf:"),
                )
            )

    async def _async_save_transcript(
        self,
        entries: list[dict[str, Any]],
        station_ids: set[str],
        peer_name: str,
        title: str,
        participant_users: set[str],
        *,
        analysis_allowed: bool = False,
        is_conference: bool = False,
        partial: bool = False,
        extra: dict[str, Any] | None = None,
        notify: bool = True,
    ) -> str | None:
        """Write the transcript file and tell the stations where it is."""
        text = format_transcript(title, entries)
        try:
            filename = await self._mgr.hass.async_add_executor_job(
                save_transcript, self._mgr.hass, text
            )
        except OSError as err:
            _LOGGER.warning("Could not save call transcript: %s", err)
            return None
        names = {
            sid: (st.label if (st := self._mgr.get_station(sid)) else sid)
            for sid in station_ids
        }
        await self._mgr.transcript_index.async_add(
            {
                "filename": filename,
                "title": title,
                "started": entries[0].get("time") or time.time(),
                "ended": time.time(),
                "lines": len(entries),
                "names": sorted({str(e.get("sender", "")) for e in entries} - {""}),
                "station_ids": sorted(station_ids),
                "user_ids": sorted(participant_users),
                "conference": is_conference,
                "partial": partial,
                "preview": [
                    f"{e.get('sender', '?')}: {e.get('text', '')}"
                    for e in entries[:PREVIEW_LINES]
                ],
                **(extra or {}),
            }
        )
        for sid in station_ids if notify else ():
            station = self._mgr.get_station(sid)
            if station is None or station.user_id not in participant_users:
                continue
            others = [n for other, n in names.items() if other != sid]
            self._mgr.send_to_station(
                sid,
                {
                    "event_type": "call_transcript",
                    "filename": filename,
                    "peer_name": ", ".join(sorted(others)) or peer_name,
                    "lines": len(entries),
                    "is_conference": is_conference,
                    "partial": partial,
                },
            )
        self._mgr.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "transcript_saved",
                "lines": len(entries),
            },
        )
        if analysis_allowed and self._mgr.brainstorm_auto_suggestions:
            task = self._mgr.hass.async_create_task(
                self._mgr._async_suggest_brainstorm(
                    filename, text, station_ids, participant_users
                ),
                name="chatassistant Brainstorm suggestions",
                eager_start=False,
            )
            self._mgr._brainstorm_tasks.add(task)
            task.add_done_callback(self._mgr._brainstorm_tasks.discard)
        return filename

    def phone_transcript_call_id(
        self, station_id: str, number: str, direction: str, started: float
    ) -> str | None:
        """Bind the dialog to a single live call before the user answers it."""
        candidates = (*self._mgr.phone.calls.values(), *self._mgr.phone._recent_calls.values())
        calls = [
            call for call in candidates
            if call.station_id == station_id
            and call.direction == direction
            and clean_number(call.number) == clean_number(number)
            and abs(call.started - started / 1000) < 30
            and call.answered is not None
            and call.number != ECHO_TEST
        ]
        if len(calls) == 1 and calls[0].key in self._mgr.phone.calls:
            return calls[0].key
        return None

    def grant_phone_transcript_analysis(
        self, station_id: str, call_id: str,
    ) -> bool:
        """Record the station's consent confirmation against a live phone call."""
        call = self._mgr.phone.calls.get(call_id)
        if (
            call is None
            or call.station_id != station_id
            or call.answered is None
            or call.number == ECHO_TEST
        ):
            return False
        self._mgr._phone_transcript_consents[station_id] = call.key
        return True

    async def async_save_phone_transcript(
        self,
        station_id: str,
        number: str,
        direction: str,
        started: float,
        entries: list[dict[str, Any]],
        call_id: str | None = None,
    ) -> str | None:
        """Save an opted-in landline transcript and link it to the Asterisk call."""
        if not self._mgr.save_transcripts:
            return None
        call = (
            self._mgr.phone.calls.get(call_id) or self._mgr.phone._recent_calls.get(call_id)
            if call_id is not None
            else self._mgr.phone.find_call_for_transcript(
                station_id, number, direction, started
            )
        )
        if (
            call is None
            or call.station_id != station_id
            or call.answered is None
            or call.number == ECHO_TEST
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="phone_call_not_found",
            )
        lines = [
            {
                "sender": home_text(
                    self._mgr.hass,
                    "transcript_me"
                    if str(entry.get("sender")) == "Ich"
                    else "transcript_other",
                ),
                "text": str(entry.get("text") or "").strip()[:2000],
                "time": float(entry.get("time") or time.time()),
            }
            for entry in entries[:3000]
        ]
        lines = [line for line in lines if line["text"]]
        if not lines:
            return None
        title = home_text(self._mgr.hass, "transcript_phone", name=call.label)
        full_transcript = "\n".join(
            f"{entry['sender']}: {entry['text']}" for entry in lines
        )
        analysis_allowed = (
            call_id is not None
            and self._mgr._phone_transcript_consents.get(station_id) == call_id
        )
        if analysis_allowed:
            del self._mgr._phone_transcript_consents[station_id]
        if self._mgr.ai_summary_enabled and analysis_allowed:
            self._mgr.hass.async_create_task(
                self._mgr.async_generate_call_summary(
                    full_transcript, call.label, {station_id}
                )
            )
        filename = await self._mgr._async_save_transcript(
            lines,
            {station_id},
            call.label,
            title,
            self._mgr._transcript_users({station_id}),
            analysis_allowed=analysis_allowed,
            extra={
                "kind": "phone",
                "phone_call_id": call.key,
                "number": call.number,
                "direction": call.direction,
                "line": call.line,
                "line_label": self._mgr.phone.line_label(call.line),
            },
        )
        if filename is not None:
            self._mgr.phone.attach_transcript(call, filename, len(lines))
        return filename

    def _record_transcript_consent(
        self, key: str, sender_id: str, targets: set[str], action: str, informed: bool
    ) -> None:
        """Track an informed request and the answers from that conversation."""
        if action in ("decline", "stop"):
            self._mgr._transcript_consents.pop(key, None)
        elif informed and action == "request":
            expected, agreed = self._mgr._transcript_consents.setdefault(key, (set(), set()))
            expected.update(targets)
            agreed.add(sender_id)
        elif informed and (consent := self._mgr._transcript_consents.get(key)):
            expected, agreed = consent
            if sender_id in expected:
                agreed.add(sender_id)

    def forward_transcript_consent(
        self, sender_id: str, action: str, informed: bool = False
    ) -> int:
        """Pass a transcription consent step to the other side(s) of the call.

        Returns how many local stations received it; peers on a paired
        remote Home Assistant cannot answer yet and are not counted.
        """
        station = self._mgr.get_station(sender_id)
        if station is None:
            return 0
        if station.conference_id:
            targets = [
                peer_id
                for peer_id in self._mgr._conferences.get(station.conference_id, set())
                if peer_id != sender_id
            ]
        elif station.current_peer_id:
            targets = [station.current_peer_id]
        else:
            return 0
        if targets and (station.conference_id or station.status == STATUS_CONNECTED):
            key = self._mgr._transcript_key(sender_id, targets[0])
            self._mgr._record_transcript_consent(
                key, sender_id, set(targets), action, informed
            )
        event = {
            "event_type": "transcript_consent",
            "analysis_notice": informed,
            "sender_id": sender_id,
            "sender_name": station.label,
            "action": action,
            "is_conference": bool(station.conference_id),
        }
        delivered = 0
        for peer_id in targets:
            peer = self._mgr.get_station(peer_id)
            if peer is None:
                continue
            if peer.is_remote:
                # Partner on the paired Home Assistant (Nabu Casa): it answers
                # through its own card, like a local station (v2.11.56)
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_to_remote(
                        "transcript_consent",
                        {
                            "consent": action, "sender_name": station.label,
                            **({"analysis_notice": True} if informed else {}),
                        },
                        target_url=peer.remote_url,
                    )
                )
                delivered += 1
                continue
            if self._mgr.send_to_station(peer_id, event):
                delivered += 1
        return delivered

    async def async_save_external_transcript(
        self, station_id: str, partner_name: str, entries: list[dict[str, Any]],
    ) -> bool:
        """Save what a room-code call wrote along (the partner has no station here).

        Room calls run browser to browser, so only the card knows the lines;
        it hands them over when the call ends (v2.11.56).
        """
        if not self._mgr.save_transcripts:
            return False
        lines: list[dict[str, Any]] = [
            {
                "sender": str(entry.get("sender") or "?")[:80],
                "text": str(entry.get("text") or "").strip()[:2000],
                "time": float(entry.get("time") or time.time()),
            }
            for entry in entries[:3000]
        ]
        lines = [line for line in lines if line["text"]]
        if not lines:
            return False
        partner = partner_name.strip()[:80] or home_text(self._mgr.hass, "transcript_partner")
        # HA cannot verify the room partner's consent to automatic AI analysis.
        filename = await self._mgr._async_save_transcript(
            lines, {station_id}, partner, home_text(self._mgr.hass, "transcript_room", name=partner),
            self._mgr._transcript_users({station_id}),
        )
        return filename is not None

    async def async_save_test_transcript(
        self, station_id: str, entries: list[dict[str, Any]]
    ) -> str | None:
        """Save a conversation simulated in the settings (v2.60.0).

        Lets the transcription and the protocol evaluation be tried without a
        call. No call_transcript event: it would attach to a recent call.
        """
        if not self._mgr.save_transcripts:
            return None
        now = time.time()
        lines: list[dict[str, Any]] = [
            {
                "sender": str(entry.get("sender") or "?").strip()[:80] or "?",
                "text": str(entry.get("text") or "").strip()[:2000],
                "time": float(entry.get("time") or now),
            }
            for entry in entries[:500]
        ]
        lines = [line for line in lines if line["text"]]
        if not lines:
            return None
        names = list(dict.fromkeys(line["sender"] for line in lines))
        return await self._mgr._async_save_transcript(
            lines,
            {station_id},
            ", ".join(names),
            home_text(self._mgr.hass, "transcript_test", names=", ".join(names)),
            self._mgr._transcript_users({station_id}),
            analysis_allowed=True,
            extra={"test": True},
            notify=False,
        )

    def forward_transcription(
        self, sender_id: str, target_id: str, text: str, is_final: bool
    ) -> None:
        """Forward speech transcription subtitles to peer (local or remote)."""
        station = self._mgr.get_station(sender_id)
        sender_name = station.label if station else sender_id

        if text and is_final and self._mgr._in_call(sender_id):
            pair_key = self._mgr._transcript_key(sender_id, target_id)
            if pair_key not in self._mgr._session_transcripts:
                self._mgr._session_transcripts[pair_key] = []
            self._mgr._session_transcripts[pair_key].append(
                {"sender": sender_name, "text": text.strip(), "time": time.time()}
            )

        if station and station.conference_id:
            conf_id = station.conference_id
            if is_final and text:
                # Finished sentences only: each one is an HTTP request (v2.18.0)
                self._mgr.fconf.relay_out(sender_id, "conf_tx", {"text": text})
            for peer_id in self._mgr._conferences.get(conf_id, set()):
                if peer_id != sender_id:
                    self._mgr.send_to_station(
                        peer_id,
                        {
                            "event_type": "transcription",
                            "sender_id": sender_id,
                            "text": text,
                            "is_final": is_final,
                            "is_conference": True,
                        },
                    )
            return

        if target_id == "all" and station is not None:
            target_id = station.current_peer_id or target_id
        target = self._mgr.get_station(target_id)
        # Like chat messages: only to the other side of the call (v2.11.17)
        if (
            station is None
            or target is None
            or (
                station.current_peer_id != target_id
                and target.current_peer_id != sender_id
            )
        ):
            return
        if target.is_remote:
            if not is_final:
                # Interim words would cost one HTTP request each; the partner
                # gets the finished sentence instead
                return
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "transcription",
                    {
                        "sender_id": sender_id,
                        "text": text,
                        "is_final": is_final,
                    },
                    target_url=target.remote_url,
                )
            )
        else:
            self._mgr.send_to_station(
                target_id,
                {
                    "event_type": "transcription",
                    "sender_id": sender_id,
                    "text": text,
                    "is_final": is_final,
                },
            )

