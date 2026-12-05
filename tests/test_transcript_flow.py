"""Flow test for call transcripts without a Home Assistant install (v2.11.51).

Runs the real SessionManager, transcripts and transcript index against small
stand-ins for the Home Assistant APIs they use:

* a conference of three stations writes along, one station leaves early and
  gets the part so far, the last one leaving produces the whole transcript;
* chat messages with millisecond timestamps do not break saving;
* the index lists a transcript only for stations that took part (admins: all);
* the live history returns the lines of the running call;
* AI processing refuses the built-in agent and passes others through.

Run: python3 -m unittest tests/test_transcript_flow.py
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import sys
import tempfile
import time
import types
from typing import Any
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components"


class _HomeAssistantError(Exception):
    pass


class _Store:
    """In-memory stand-in for homeassistant.helpers.storage.Store."""

    saved: dict[str, Any] = {}

    def __init__(self, hass: Any, version: int, key: str, private: bool = False) -> None:
        self.key = key

    async def async_load(self) -> Any:
        return self.saved.get(self.key)

    def async_delay_save(self, data_func: Any, delay: float = 0) -> None:
        self.saved[self.key] = data_func()


def _install_stubs() -> None:
    def mod(name: str, **attrs: Any) -> types.ModuleType:
        module = types.ModuleType(name)
        module.__dict__.update(attrs)
        sys.modules[name] = module
        return module

    mod("homeassistant")
    mod("homeassistant.components")
    mod(
        "homeassistant.components.websocket_api",
        ActiveConnection=object,
        event_message=lambda sub, data: {"id": sub, "event": data},
    )
    mod(
        "homeassistant.core",
        HomeAssistant=object,
        Event=object,
        CALLBACK_TYPE=object,
        callback=lambda func: func,
    )
    mod("homeassistant.exceptions", HomeAssistantError=_HomeAssistantError)
    mod("homeassistant.helpers")
    mod(
        "homeassistant.helpers.device_registry",
        async_get=lambda hass: types.SimpleNamespace(async_get=lambda device_id: None),
    )
    mod(
        "homeassistant.helpers.entity_registry",
        async_get=lambda hass: types.SimpleNamespace(entities={}),
        RegistryEntry=object,
    )
    mod("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda hass: None)
    mod("homeassistant.helpers.dispatcher", async_dispatcher_send=lambda *a, **k: None)
    mod(
        "homeassistant.helpers.event",
        async_call_later=lambda *a, **k: (lambda: None),
        async_track_time_interval=lambda *a, **k: (lambda: None),
        async_track_point_in_utc_time=lambda *a, **k: (lambda: None),
        async_track_state_change_event=lambda *a, **k: (lambda: None),
    )
    if "aiohttp" not in sys.modules:
        mod("aiohttp", ClientError=OSError, ClientTimeout=lambda **k: None)
    mod("homeassistant.helpers.storage", Store=_Store)
    mod("homeassistant.const")
    mod("homeassistant.util", slugify=lambda value: str(value).lower())
    mod("homeassistant.util.dt", now=lambda: __import__("datetime").datetime.now())
    if "cryptography" not in sys.modules:
        class _Fernet:
            @classmethod
            def generate_key(cls) -> bytes:
                return b"test-key"

            def __init__(self, _key: bytes) -> None:
                pass

            def encrypt(self, value: bytes) -> bytes:
                return value

            def decrypt(self, value: bytes) -> bytes:
                return value

        class _AesGcm:
            def __init__(self, _key: bytes) -> None:
                pass

        mod("cryptography")
        mod("cryptography.exceptions", InvalidTag=ValueError)
        mod("cryptography.fernet", Fernet=_Fernet, InvalidToken=ValueError)
        mod("cryptography.hazmat")
        mod("cryptography.hazmat.primitives")
        mod("cryptography.hazmat.primitives.ciphers")
        mod("cryptography.hazmat.primitives.ciphers.aead", AESGCM=_AesGcm)
    # The package itself without its __init__ (that needs a real Home Assistant)
    mod("chatassistant", __path__=[str(ROOT / "chatassistant")])


class _Connection:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def send_message(self, message: dict[str, Any]) -> None:
        self.events.append(message["event"])


class _Hass:
    def __init__(self, config_dir: str) -> None:
        self.tasks: list[asyncio.Task[Any]] = []
        self.config = types.SimpleNamespace(path=lambda *parts: str(Path(config_dir, *parts)))
        self.bus = types.SimpleNamespace(
            async_fire=lambda *a, **k: None, async_listen=lambda *a, **k: (lambda: None)
        )
        self.service_calls: list[dict[str, Any]] = []

        async def async_call(domain: str, service: str, data: dict[str, Any], **kwargs: Any) -> Any:
            self.service_calls.append(data)
            return {"response": {"response_type": "action_done", "speech": {"plain": {"speech": "Kurz gesagt: Milchreis."}}}}

        self.services = types.SimpleNamespace(async_call=async_call)

    def async_create_task(self, coro: Any) -> asyncio.Task[Any]:
        task = asyncio.get_running_loop().create_task(coro)
        self.tasks.append(task)
        return task

    async def async_add_executor_job(self, func: Any, *args: Any) -> Any:
        return func(*args)

    async def settle(self) -> None:
        while self.tasks:
            pending, self.tasks = self.tasks, []
            await asyncio.gather(*pending)


class TranscriptFlowTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _install_stubs()
        import chatassistant.session_manager as session_manager  # noqa: PLC0415

        cls.sm = session_manager

    async def asyncSetUp(self) -> None:
        _Store.saved = {}
        self.tmp = tempfile.mkdtemp()
        self.hass = _Hass(self.tmp)
        self.manager = self.sm.SessionManager(self.hass)
        self.manager.ai_summary_enabled = False
        self.conns: dict[str, _Connection] = {}
        for sid, name in (("a", "iPhone"), ("b", "Android-Tablet"), ("c", "Windows-PC")):
            conn = _Connection()
            self.conns[sid] = conn
            self.manager.register_station(sid, name, conn)
            self.manager.set_station_subscription(sid, 1)

    def events(self, sid: str, kind: str) -> list[dict[str, Any]]:
        return [e for e in self.conns[sid].events if e.get("event_type") == kind]

    async def test_conference_partial_then_full(self) -> None:
        for sid in ("a", "b", "c"):
            self.manager.join_conference(sid)
        self.manager.forward_transcription("a", "all", "So wird erstmal Milchreis gekocht.", True)
        self.manager.forward_transcription("b", "all", "Das muss heute klappen.", True)
        # chat with a millisecond timestamp, as the card sends it
        self.manager.forward_chat_message("c", "all", "Bin dabei", None, 1764675600123)

        live = self.manager.current_transcript("b")
        self.assertEqual([e["sender"] for e in live], ["iPhone", "Android-Tablet", "Windows-PC"])

        self.manager.leave_conference("a")
        await self.hass.settle()
        part = self.events("a", "call_transcript")
        self.assertEqual(len(part), 1)
        self.assertTrue(part[0]["partial"])
        self.assertEqual(part[0]["lines"], 3)

        self.manager.forward_transcription("b", "all", "Und noch ein Satz danach.", True)
        self.manager.leave_conference("b")
        self.manager.leave_conference("c")
        await self.hass.settle()
        full = self.events("c", "call_transcript")
        self.assertEqual(len(full), 1)
        self.assertFalse(full[0]["partial"])
        self.assertEqual(full[0]["lines"], 4)
        # the early leaver gets the whole one too
        self.assertEqual(len(self.events("a", "call_transcript")), 2)

        text = Path(self.tmp, "chatassistant", "transcripts", full[0]["filename"]).read_text()
        self.assertTrue(text.startswith("Hauskonferenz – "))
        self.assertIn("Windows-PC: Bin dabei", text)

        index = self.manager.transcript_index
        mine = await index.async_list("a", everything=False)
        self.assertEqual(len(mine), 2)  # its part and the whole one
        self.assertNotIn("station_ids", mine[0])
        self.assertEqual(mine[0]["preview"][0], "iPhone: So wird erstmal Milchreis gekocht.")
        self.assertEqual(await index.async_list("zz", everything=False), [])
        # a's part, b's part (b also left while c stayed), the whole one
        self.assertEqual(len(await index.async_list(None, everything=True)), 3)

        await index.async_remove(full[0]["filename"])
        self.assertEqual(len(await index.async_list("a", everything=False)), 1)

    async def test_one_to_one_call_and_live_history(self) -> None:
        a = self.manager.get_station("a")
        b = self.manager.get_station("b")
        a.current_peer_id, a.status = "b", "busy"
        b.current_peer_id, b.status = "a", "busy"
        self.manager.forward_transcription("a", "b", "Hallo?", True)
        self.manager.forward_transcription("a", "b", "nicht final", False)
        self.assertEqual([e["text"] for e in self.manager.current_transcript("b")], ["Hallo?"])
        self.assertIsNone(self.manager.current_transcript("c"))

    async def test_ai_processing(self) -> None:
        self.manager.conversation_agent = "conversation.home_assistant"
        with self.assertRaises(_HomeAssistantError):
            await self.manager.async_process_transcript("x: y", "summary")
        answer = await self.manager.async_process_transcript(
            "x: y", "tasks", agent_id="conversation.google_ai_conversation"
        )
        self.assertEqual(answer, "Kurz gesagt: Milchreis.")
        self.assertEqual(self.hass.service_calls[-1]["agent_id"], "conversation.google_ai_conversation")
        with self.assertRaises(_HomeAssistantError):
            await self.manager.async_process_transcript("x: y", "custom", prompt=" ")

    async def test_summary_skips_builtin_agent(self) -> None:
        self.manager.ai_summary_enabled = True
        self.manager.conversation_agent = "conversation.home_assistant"
        self.assertIsNone(await self.manager.async_generate_call_summary("a: b"))
        self.assertEqual(self.hass.service_calls, [])

    async def test_phone_transcript_links_active_and_finished_call(self) -> None:
        from chatassistant.telephony import PhoneCall

        started = time.time()
        call = PhoneCall(
            key="phone-1",
            direction="out",
            number="030123456",
            name="Büro",
            started=started,
            answered=started + 1,
            station_id="a",
            line="siptrunk2",
        )
        self.manager.phone.calls[call.key] = call
        filename = await self.manager.async_save_phone_transcript(
            "a",
            call.number,
            call.direction,
            call.started * 1000,
            [
                {"sender": "Ich", "text": "Hallo, ist Peter da?", "time": started + 2},
                {"sender": "Gegenstelle", "text": "Ja, einen Moment.", "time": started + 3},
            ],
        )
        self.assertIsNotNone(filename)
        self.assertEqual(call.transcript_filename, filename)
        saved = Path(
            self.tmp, "chatassistant", "transcripts", str(filename)
        ).read_text(encoding="utf-8")
        self.assertIn("Ich: Hallo, ist Peter da?", saved)
        self.assertIn("Gegenstelle: Ja, einen Moment.", saved)

        self.manager.phone.calls.pop(call.key)
        self.manager.phone._remember_recent(call, started + 5)
        later = await self.manager.async_save_phone_transcript(
            "a",
            call.number,
            call.direction,
            call.started * 1000,
            [{"sender": "Ich", "text": "Danke und tschüss.", "time": started + 4}],
        )
        self.assertIsNotNone(later)

        index = await self.manager.transcript_index.async_list("a", everything=False)
        self.assertEqual(index[0]["kind"], "phone")
        self.assertEqual(index[0]["phone_call_id"], "phone-1")
        self.manager.call_log.add_phone(call, started + 5, "answered")
        record = self.manager.call_log.records("a", None, False)[0]
        self.assertEqual(record["transcript_file"], later)
        self.assertEqual(
            self.manager.call_log.remove_phone_transcripts([str(later)]), 1
        )
        self.assertIsNone(
            self.manager.call_log.records("a", None, False)[0]["transcript_file"]
        )

    async def test_legacy_prompt_replaced(self) -> None:
        from chatassistant.const import DEFAULT_AI_PROMPT, LEGACY_AI_PROMPT  # noqa: PLC0415

        self.manager.update_config({"ai_prompt": LEGACY_AI_PROMPT})
        self.assertEqual(self.manager.ai_prompt, DEFAULT_AI_PROMPT)


if __name__ == "__main__":
    unittest.main()
