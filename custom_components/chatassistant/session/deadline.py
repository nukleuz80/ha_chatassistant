"""Timers of calls and stations that keep their time across an entry reload."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later


class Deadline:
    """Run an action once at a fixed time; calling the deadline cancels it.

    The session manager outlives a reload, and with it ringing calls and
    stations in their reconnect window. While the entry is unloaded nothing
    may run, so the deadline pauses and resumes at the same point in time.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        delay: float,
        action: Callable[[datetime], None],
    ) -> None:
        self._hass = hass
        self._action = action
        self._when = hass.loop.time() + delay
        self._unsub: CALLBACK_TYPE | None = None
        self._over = False
        self.resume()

    @callback
    def resume(self) -> None:
        """Plan the action again; an overdue one runs right away."""
        if self._over or self._unsub:
            return
        delay = max(0.0, self._when - self._hass.loop.time())
        self._unsub = async_call_later(self._hass, delay, self._run)

    @callback
    def pause(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def __call__(self) -> None:
        """Cancel for good."""
        self._over = True
        self.pause()

    @callback
    def _run(self, now: datetime) -> None:
        self._unsub = None
        self._over = True
        self._action(now)
