"""Night shift: the parent on duty gets the cry alarm first.

Off until somebody takes the shift. While one is on duty, a cry alarm goes
to that parent's phones only; cards of the other parents get it silently.
Unless somebody confirms within the grace period, the same alarm goes to
everybody, loud. The deadline exists before the first push is sent, so a
confirmation counts from the first moment. In doubt everybody is woken: when
the phone on duty does not take the alarm, when the shift is older than
DUTY_MAX_S, and when the saved state cannot be read after a restart.
Warnings about the monitor itself (offline, battery, room climate) never
pass through here and always go to everybody.

Each held alarm has its own ID, belongs to one monitor session and lists the
accounts it was sent to: only they can confirm it, and only this alarm. An
escalation that no provider took stays and is tried again; it ends only once
delivered, confirmed or stale. Deadlines are stored as points in time, so
they survive a reload and a restart; an overdue one goes out once Home
Assistant has started and the monitor is back.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime
from functools import partial
import logging
import re
from typing import Any
from uuid import uuid4

from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .flush_store import FlushableStore

_LOGGER = logging.getLogger(__name__)

STORE_KEY = f"{DOMAIN}.night_shift"
STORE_VERSION = 1
# Without a confirmation, everybody is woken after this many seconds.
GRACE_S = 120
# A forgotten shift must not hold back alarms the next night.
DUTY_MAX_S = 14 * 3600
# An escalation nobody took is tried again after these pauses (the last repeats).
RETRY_S = (15, 30, 60, 120, 300)
# An unreadable store is read again after this many seconds.
LOAD_RETRY_S = 30
# Unload waits this long for an escalation that is being sent.
STOP_WAIT_S = 15
# A silent card learns for this long that its alarm was confirmed
SETTLED_S = 3600
# A stronger alarm replaces a weaker one that still waits, never the reverse.
STRENGTH = {"level": 0, "frigate": 1, "yamnet": 2}
ALARM_ID = re.compile(r"^[0-9a-f]{32}$")

# (alarm ID, source, session binding, trigger) -> True if a provider took it
Escalate = Callable[[str, str, str, str], Awaitable[bool]]


def _now() -> float:
    return dt_util.utcnow().timestamp()


def _number(value: object) -> bool:
    # Exclude NaN, infinities and out-of-range timestamps before scheduling.
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and 0 <= value < 253402300799
    )


def _entry(raw: object) -> dict[str, Any] | None:
    """A stored alarm, or None if any part is damaged."""
    if not isinstance(raw, dict):
        return None
    users = raw.get("users")
    if not (
        isinstance(raw.get("source"), str)
        and isinstance(raw.get("bind"), str)
        and isinstance(raw.get("trigger"), str)
        and raw["trigger"] in STRENGTH
        and _number(raw.get("due"))
        and _number(raw.get("since"))
        and isinstance(users, list)
        and all(isinstance(user, str) for user in users)
    ):
        return None
    return {
        "source": raw["source"],
        "bind": raw["bind"],
        "trigger": raw["trigger"],
        "due": float(raw["due"]),
        "since": float(raw["since"]),
        "users": list(users),
        "extended": bool(raw.get("extended")),
        "woken": raw.get("woken") is True,
        **({"routes": raw["routes"]} if isinstance(raw.get("routes"), dict) else {}),
    }


class NightShift:
    """Who is on duty and which alarms still wait for a confirmation."""

    def __init__(
        self,
        hass: HomeAssistant,
        escalate: Escalate,
        release: Callable[[str], None] | None = None,
        camera: Callable[[str, str], str | None] | None = None,
    ) -> None:
        """Nothing is held back until somebody takes the shift."""
        self._hass = hass
        self._escalate = escalate
        self._release = release
        self._camera = camera
        self._store = FlushableStore(
            hass, STORE_VERSION, STORE_KEY, private=True, atomic_writes=True
        )
        self._duty: dict[str, Any] | None = None
        # Rating buttons are valid only while the incident remains in memory.
        self._ratings: dict[str, str] = {}
        # A push link was resolved but the live view hasn't connected yet.
        self._opening: dict[str, set[tuple[str, str]]] = {}
        self._pending: dict[str, dict[str, Any]] = {}
        self._timers: dict[str, CALLBACK_TYPE] = {}
        # Escalations being sent: never started twice
        self._sending: dict[str, asyncio.Task[None]] = {}
        self._tries: dict[str, int] = {}
        # Recently confirmed alarms and their recipients: a silent card closes
        # only for these, any other alarm that vanished it rings for.
        self._settled: dict[str, tuple[float, frozenset[str], str]] = {}
        self._running = False
        self._starting: CALLBACK_TYPE | None = None
        self._reread: CALLBACK_TYPE | None = None
        self._loading: asyncio.Task[None] | None = None
        self._loaded = False
        # Changed before the saved state was read: saved once it is.
        self._dirty = False
        # The saved state could not be read: an alarm may have been held back.
        self.lost = False

    async def async_load(self) -> None:
        """Read the saved shift; a damaged part counts as lost.

        Only a completed read counts: after an error or an interrupted read
        the next call reads again, and nothing overwrites the saved alarms
        before.
        """
        if self._loaded:
            return
        try:
            raw = await self._store.async_load()
        except Exception as err:  # noqa: BLE001 - any damage: wake everybody
            if not self.lost:
                _LOGGER.warning("Night shift state unreadable (%s)", type(err).__name__)
            self.lost = True
            self._read_later()
            return
        self._loaded = True
        damaged = self._merge(raw)
        if self.lost and not damaged:
            _LOGGER.info("Night shift state readable again")
        self.lost = damaged
        if self._dirty:
            self._dirty = False
            self._save()
        if self._running:
            for alarm in list(self._pending):
                self._schedule(alarm)

    def _merge(self, raw: object) -> bool:
        """Take the saved state; what changed in memory since wins. True if damaged."""
        if raw is None:
            return False
        if not isinstance(raw, dict):
            return True
        lost = False
        duty = raw.get("duty")
        if (
            isinstance(duty, dict)
            and isinstance(duty.get("user"), str)
            and duty["user"]
            and _number(duty.get("since"))
        ):
            if self._duty is None and not self._dirty:
                self._duty = {"user": duty["user"], "since": float(duty["since"])}
        elif duty is not None:
            lost = True
        pending = raw.get("pending", {})
        if not isinstance(pending, dict):
            return True
        for alarm, stored in pending.items():
            entry = _entry(stored)
            if not isinstance(alarm, str) or not ALARM_ID.match(alarm) or not entry:
                lost = True
            elif alarm not in self._pending:
                self._pending[alarm] = entry
        return lost

    def _read_later(self) -> None:
        if self._reread or not self._running:
            return

        @callback
        def again(_when: datetime) -> None:
            self._reread = None
            self._loading = self._hass.async_create_task(
                self.async_load(), name="chatassistant_night_shift_load"
            )

        self._reread = async_call_later(self._hass, LOAD_RETRY_S, again)

    async def async_flush(self) -> None:
        """Entry unload: the next instance must read the latest state."""
        await self._store.async_flush()

    def _save(self) -> None:
        if not self._loaded:
            # Never overwrite saved alarms that could not be read yet
            self._dirty = True
            return
        self._store.async_delay_save(
            lambda: {"duty": self._duty, "pending": self._pending}
        )

    # ------------------------------------------------------------- duty
    def on_duty(self) -> str | None:
        """The user on duty, or None: then every alarm goes to everybody."""
        duty = self._duty
        if self.lost:
            return None
        if duty is None:
            return None
        if not 0 <= _now() - duty["since"] < DUTY_MAX_S:
            self._duty = None
            self._save()
            return None
        return str(duty["user"])

    def _allowed(self, user: User, entry: dict[str, Any]) -> str | None:
        """Return the permitted camera, an empty string for none, or deny."""
        if user.id not in entry["users"] or not self._camera:
            return None
        camera = self._camera(entry["source"], entry["bind"])
        if camera and not user.permissions.check_entity(camera, POLICY_READ):
            return None
        return camera

    def status(self, user: User) -> dict[str, Any]:
        """What a card may show: only the alarms this account may confirm.

        Who is on duty is no secret in the house: everybody with the baby
        monitor area may take the shift as well.
        """
        duty = self.on_duty()
        since = self._duty["since"] if duty and self._duty else None
        alarms = [
            {"id": alarm, "source": entry["source"], "trigger": entry["trigger"]}
            for alarm, entry in self._pending.items()
            if self._allowed(user, entry) is not None
        ]
        cutoff = _now() - SETTLED_S
        self._settled = {
            alarm: seen for alarm, seen in self._settled.items() if seen[0] > cutoff
        }
        return {
            "on_duty": duty,
            "mine": duty is not None and duty == user.id,
            "since": dt_util.utc_from_timestamp(since).isoformat() if since else None,
            "waiting": len(alarms),
            "alarms": alarms,
            "settled": [
                alarm
                for alarm, (_, users, camera) in self._settled.items()
                if user.id in users
                and (not camera or user.permissions.check_entity(camera, POLICY_READ))
            ],
            # Saved state unreadable: every alarm goes to everybody
            "lost": self.lost,
            "grace": GRACE_S,
        }

    def start(self, user_id: str) -> None:
        """Take the shift; it replaces the shift of somebody else."""
        self._duty = {"user": user_id, "since": _now()}
        # Never hold new alarms while a failed read is still pending.
        self.lost = not self._loaded
        self._save()

    def end(self, user_id: str, admin: bool) -> bool:
        """End the own shift (administrators any shift).

        An alarm still waiting for a confirmation goes to everybody at once;
        one that is being sent already is not sent twice.
        """
        duty = self.on_duty()
        if duty is None:
            return True
        if duty != user_id and not admin:
            return False
        self._duty = None
        self._save()
        for alarm in list(self._pending):
            self._fire(alarm)
        return True

    # ----------------------------------------------------------- alarms
    def hold(
        self,
        source: str,
        bind: str,
        trigger: str,
        users: set[str],
        rating: str | None = None,
    ) -> str:
        """Before the push to the phone on duty: everybody follows unless confirmed.

        A repeated alarm of the same session keeps the first deadline and
        takes the stronger trigger. Once its escalation is on its way, a new
        alarm gets a deadline of its own. Returns the ID of the alarm.
        """
        for alarm, entry in self._pending.items():
            if (
                entry["source"] == source
                and entry["bind"] == bind
                and alarm not in self._sending
            ):
                if STRENGTH.get(trigger, 0) > STRENGTH.get(entry["trigger"], 0):
                    entry["trigger"] = trigger
                entry["users"] = sorted(set(entry["users"]) | users)
                if rating:
                    self._ratings[alarm] = rating
                self._save()
                return alarm
        alarm = uuid4().hex
        if rating:
            self._ratings[alarm] = rating
        now = _now()
        self._pending[alarm] = {
            "source": source,
            "bind": bind,
            "trigger": trigger,
            "due": now + GRACE_S,
            "since": now,
            "users": sorted(users),
            "extended": False,
        }
        self._save()
        self._schedule(alarm)
        return alarm

    def now(self, alarm: str) -> None:
        """The phone on duty did not take it: everybody at once, unless confirmed."""
        self._fire(alarm)

    def waiting(self, source: str) -> bool:
        """An alarm of this monitor waits for a confirmation or its delivery."""
        return any(entry["source"] == source for entry in self._pending.values())

    def bound(self, bind: str) -> bool:
        """An alarm of this session still waits."""
        return any(entry["bind"] == bind for entry in self._pending.values())

    def detach(self, bind: str, routes: dict[str, object]) -> None:
        """Keep only delivery information when a monitor will not be restored."""
        for entry in self._pending.values():
            if entry["bind"] == bind:
                entry["routes"] = routes
        self._save()

    def routes(self, bind: str) -> dict[str, object] | None:
        """Delivery information of an ended session, if still needed."""
        for entry in self._pending.values():
            if entry["bind"] == bind and isinstance(
                routes := entry.get("routes"), dict
            ):
                return routes
        return None

    def pending(self, alarm: str) -> bool:
        """Check again after asynchronous preparation and before sending."""
        return alarm in self._pending

    def wake_once(self, alarm: str) -> bool:
        """Only the external providers need retries."""
        entry = self._pending[alarm]
        if entry.get("woken"):
            return False
        entry["woken"] = True
        self._save()
        return True

    def rating(self, alarm: str) -> str | None:
        """The incident that belongs to this alarm."""
        return self._ratings.get(alarm)

    def acknowledge(self, user: User, source: str, alarm: str) -> bool:
        """Somebody goes: nobody else is woken for this alarm.

        Only an account the alarm was sent to confirms it, and only this one.
        """
        entry = self._pending.get(alarm)
        if entry is None or entry["source"] != source:
            return False
        camera = self._allowed(user, entry)
        if camera is None:
            return False
        self._settled[alarm] = (_now(), frozenset(entry["users"]), camera)
        self._forget(alarm)
        _LOGGER.debug("Night shift alarm confirmed")
        self._save()
        return True

    def opening(self, user_id: str, station: str, bind: str) -> None:
        """Associate the next resume from this card with the current alarm only."""
        if user_id != self.on_duty():
            return
        for alarm, entry in self._pending.items():
            if entry["bind"] == bind and user_id in entry["users"]:
                self._opening.setdefault(alarm, set()).add((user_id, station))

    def viewed(
        self, user_id: str, source: str, bind: str, *, resume_from: str | None = None
    ) -> None:
        """The parent on duty opened the live view: one extension, no more."""
        if user_id != self.on_duty():
            return
        for alarm, entry in self._pending.items():
            if (
                entry["source"] != source
                or entry["bind"] != bind
                or entry["extended"]
                or user_id not in entry["users"]
                or alarm in self._sending
                or (
                    resume_from is not None
                    and (user_id, resume_from) not in self._opening.get(alarm, ())
                )
            ):
                continue
            self._opening.pop(alarm, None)
            entry["extended"] = True
            entry["due"] = max(entry["due"], _now()) + GRACE_S
            self._save()
            self._schedule(alarm)

    def _forget(self, alarm: str) -> None:
        self._cancel(alarm)
        self._tries.pop(alarm, None)
        self._ratings.pop(alarm, None)
        self._opening.pop(alarm, None)
        bind = self._pending.pop(alarm)["bind"]
        if self._release and not self.bound(bind):
            self._release(bind)

    # ----------------------------------------------------------- timers
    @callback
    def pause(self) -> None:
        """Entry unload: deadlines wait, nothing is sent without a monitor."""
        self._running = False
        self._opening.clear()
        if self._starting:
            self._starting()
            self._starting = None
        if self._reread:
            self._reread()
            self._reread = None
        for alarm in list(self._timers):
            self._cancel(alarm)

    async def async_stop(self) -> None:
        """Before the monitors stop: let a running escalation finish, then pause.

        One that does not finish in time is cancelled and stays saved: the next
        instance sends it again rather than never.
        """
        self.pause()
        if self._loading:
            self._loading.cancel()
            await asyncio.gather(self._loading, return_exceptions=True)
            self._loading = None
        if tasks := list(self._sending.values()):
            _done, late = await asyncio.wait(tasks, timeout=STOP_WAIT_S)
            for task in late:
                task.cancel()
            if late:
                await asyncio.gather(*late, return_exceptions=True)
        await self.async_flush()

    @callback
    def resume(self) -> None:
        """Monitor restored: deadlines go on once HA has started, overdue ones at once.

        Push services may still be missing while Home Assistant starts.
        """
        if self._starting:
            self._starting()

        @callback
        def started(_hass: HomeAssistant) -> None:
            self._starting = None
            self._running = True
            if not self._loaded:
                self._read_later()
            for alarm in list(self._pending):
                self._schedule(alarm)

        self._starting = async_at_started(self._hass, started)

    def _cancel(self, alarm: str) -> None:
        if unsub := self._timers.pop(alarm, None):
            unsub()

    def _schedule(self, alarm: str) -> None:
        self._cancel(alarm)
        if not self._running or alarm in self._sending:
            return
        delay = max(0.0, self._pending[alarm]["due"] - _now())
        self._timers[alarm] = async_call_later(
            self._hass, delay, partial(self._due, alarm)
        )

    @callback
    def _due(self, alarm: str, _when: datetime) -> None:
        self._timers.pop(alarm, None)
        self._fire(alarm)

    def _fire(self, alarm: str) -> None:
        if alarm not in self._pending or alarm in self._sending:
            return
        self._cancel(alarm)
        if not self._running:
            # Unloading or still starting: due at once when running again
            self._pending[alarm]["due"] = min(self._pending[alarm]["due"], _now())
            self._save()
            return
        entry = self._pending[alarm]
        if _now() - entry["since"] >= DUTY_MAX_S:
            _LOGGER.warning(
                "Night shift alarm given up after %s hours", DUTY_MAX_S // 3600
            )
            self._forget(alarm)
            self._save()
            return
        task = self._hass.async_create_task(
            self._send(alarm, entry), name="chatassistant_night_shift"
        )
        # Tasks start eagerly: one that is done already is not on its way
        if not task.done():
            self._sending[alarm] = task

    async def _send(self, alarm: str, entry: dict[str, Any]) -> None:
        # Keep the alarm pending until delivery, even across a restart.
        delivered = False
        try:
            delivered = await self._escalate(
                alarm, entry["source"], entry["bind"], entry["trigger"]
            )
        except Exception as err:  # noqa: BLE001 - providers fail on their own
            _LOGGER.warning("Night shift alarm failed (%s)", type(err).__name__)
        finally:
            self._sending.pop(alarm, None)
        if self._pending.get(alarm) is not entry:
            return  # confirmed in the meantime
        if delivered:
            self._forget(alarm)
            self._save()
            return
        tries = self._tries[alarm] = self._tries.get(alarm, 0) + 1
        entry["due"] = _now() + RETRY_S[min(tries, len(RETRY_S)) - 1]
        self._save()
        self._schedule(alarm)
