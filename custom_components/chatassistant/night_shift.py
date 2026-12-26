"""Night shift: the parent on duty gets the cry alarm first (stage 1).

Off until somebody takes the shift. While one is on duty, a cry alarm goes
to that parent's phones only; cards of the other parents get it silently.
Unless somebody confirms within the grace period, the same alarm goes to
everybody, loud. The deadline exists before the first push is sent, so a
confirmation counts from the first moment. In doubt everybody is woken: when
the phone on duty does not take the alarm, when the shift is older than
DUTY_MAX_S, and when the saved state cannot be read after a restart.
Warnings about the monitor itself (offline, battery, room climate) never
pass through here and always go to everybody.

Deadlines are stored as points in time, so they survive a reload and a
restart; an overdue one goes out as soon as the monitor is back.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from functools import partial
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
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

# (source, trigger) -> True if a provider took the alarm
Escalate = Callable[[str, str], Awaitable[bool]]


def _now() -> float:
    return dt_util.utcnow().timestamp()


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


class NightShift:
    """Who is on duty and which alarms still wait for a confirmation."""

    def __init__(self, hass: HomeAssistant, escalate: Escalate) -> None:
        """Nothing is held back until somebody takes the shift."""
        self._hass = hass
        self._escalate = escalate
        self._store = FlushableStore(
            hass, STORE_VERSION, STORE_KEY, private=True, atomic_writes=True
        )
        self._duty: dict[str, Any] | None = None
        # source -> {"due", "trigger", "extended"}
        self._pending: dict[str, dict[str, Any]] = {}
        self._timers: dict[str, CALLBACK_TYPE] = {}
        self._running = False
        self._loaded = False
        # The saved state could not be read: an alarm may have been held back.
        self.lost = False

    async def async_load(self) -> None:
        """Read the saved shift once; a damaged part counts as lost."""
        if self._loaded:
            return
        self._loaded = True
        try:
            raw = await self._store.async_load()
        except Exception as err:  # noqa: BLE001 - any damage: wake everybody
            _LOGGER.warning("Night shift state unreadable (%s)", type(err).__name__)
            self.lost = True
            return
        if raw is None:
            return
        if not isinstance(raw, dict):
            self.lost = True
            return
        duty = raw.get("duty")
        if (
            isinstance(duty, dict)
            and isinstance(duty.get("user"), str)
            and duty["user"]
            and _number(duty.get("since"))
        ):
            self._duty = {"user": duty["user"], "since": float(duty["since"])}
        elif duty is not None:
            self.lost = True
        pending = raw.get("pending", {})
        if not isinstance(pending, dict):
            self.lost = True
            return
        for source, entry in pending.items():
            if (
                isinstance(source, str)
                and isinstance(entry, dict)
                and _number(entry.get("due"))
                and isinstance(entry.get("trigger"), str)
            ):
                self._pending[source] = {
                    "due": float(entry["due"]),
                    "trigger": entry["trigger"],
                    "extended": bool(entry.get("extended")),
                }
            else:
                self.lost = True

    async def async_flush(self) -> None:
        """Entry unload: the next instance must read the latest state."""
        await self._store.async_flush()

    def _save(self) -> None:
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
        if _now() - duty["since"] > DUTY_MAX_S:
            self._duty = None
            self._save()
            return None
        return str(duty["user"])

    def status(self, user_id: str) -> dict[str, Any]:
        """What a card may show; who is on duty is no secret in the house."""
        duty = self.on_duty()
        since = self._duty["since"] if duty and self._duty else None
        return {
            "on_duty": duty,
            "mine": duty is not None and duty == user_id,
            "since": dt_util.utc_from_timestamp(since).isoformat() if since else None,
            "waiting": len(self._pending),
            # Saved state unreadable: every alarm goes to everybody
            "lost": self.lost,
            "grace": GRACE_S,
        }

    def start(self, user_id: str) -> None:
        """Take the shift; it replaces the shift of somebody else."""
        self._duty = {"user": user_id, "since": _now()}
        # A new shift is a valid state again
        self.lost = False
        self._save()

    def end(self, user_id: str, admin: bool) -> bool:
        """End the own shift (administrators any shift).

        An alarm still waiting for a confirmation goes to everybody at once.
        """
        duty = self.on_duty()
        if duty is None:
            return True
        if duty != user_id and not admin:
            return False
        self._duty = None
        self._save()
        for source in list(self._pending):
            self._fire(source)
        return True

    # ----------------------------------------------------------- alarms
    def hold(self, source: str, trigger: str) -> None:
        """Before the push to the phone on duty: everybody follows unless confirmed.

        A repeated alarm keeps the first deadline.
        """
        if source in self._pending:
            return
        self._pending[source] = {
            "due": _now() + GRACE_S,
            "trigger": trigger,
            "extended": False,
        }
        self._save()
        self._schedule(source)

    def drop(self, source: str) -> bool:
        """The phone on duty did not take it: True if it still waited.

        The caller then wakes everybody at once; False means somebody
        confirmed in the meantime.
        """
        if source not in self._pending:
            return False
        self._cancel(source)
        del self._pending[source]
        self._save()
        return True

    def waiting(self, source: str) -> bool:
        """An alarm of this monitor waits for a confirmation."""
        return source in self._pending

    def acknowledge(self, user_id: str) -> int:
        """Somebody goes: nobody else is woken for the alarms so far."""
        count = len(self._pending)
        for source in list(self._pending):
            self._cancel(source)
            del self._pending[source]
        if count:
            _LOGGER.debug("Night shift alarm confirmed")
            self._save()
        return count

    def viewed(self, user_id: str, source: str) -> None:
        """The parent on duty opened the live view: one extension, no more."""
        entry = self._pending.get(source)
        if entry is None or entry["extended"] or user_id != self.on_duty():
            return
        entry["extended"] = True
        entry["due"] = max(entry["due"], _now()) + GRACE_S
        self._save()
        self._schedule(source)

    # ----------------------------------------------------------- timers
    @callback
    def pause(self) -> None:
        """Entry unload: deadlines wait, nothing is sent without a monitor."""
        self._running = False
        for source in list(self._timers):
            self._cancel(source)

    @callback
    def resume(self) -> None:
        """Monitor restored: deadlines go on, overdue ones at once."""
        self._running = True
        for source in self._pending:
            self._schedule(source)

    def _cancel(self, source: str) -> None:
        if unsub := self._timers.pop(source, None):
            unsub()

    def _schedule(self, source: str) -> None:
        self._cancel(source)
        if not self._running:
            return
        delay = max(0.0, self._pending[source]["due"] - _now())
        self._timers[source] = async_call_later(
            self._hass, delay, partial(self._due, source)
        )

    @callback
    def _due(self, source: str, _when: datetime) -> None:
        self._timers.pop(source, None)
        self._fire(source)

    def _fire(self, source: str) -> None:
        self._cancel(source)
        if (entry := self._pending.get(source)) is None:
            return
        self._hass.async_create_task(
            self._send(source, entry), name="chatassistant_night_shift"
        )

    async def _send(self, source: str, entry: dict[str, Any]) -> None:
        # Kept until sent: a restart in between sends it once more rather than never.
        try:
            await self._escalate(source, entry["trigger"])
        except Exception as err:  # noqa: BLE001 - providers fail on their own
            _LOGGER.warning("Night shift alarm failed (%s)", type(err).__name__)
        finally:
            if self._pending.get(source) is entry:
                del self._pending[source]
                self._save()
