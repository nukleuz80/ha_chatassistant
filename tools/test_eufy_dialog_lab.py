from __future__ import annotations

import csv
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
import termios
import time
from types import SimpleNamespace
import wave

import eufy_dialog_lab as lab
import numpy as np
import pytest
from test_eufy_talkback_probe import Socket


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("DHL Paket mit Nachnahme", "help"),
        ("Nachname", "help"),
        ("Nachnamen", "help"),
        ("DPD, brauche Unterschrift", "help"),
        ("Post Ident", "help"),
        ("Zoll", "help"),
        ("Hier darf ich das Paket von der Tür abstellen", "liability"),
        ("Hermes, darf ich das Paket vor der Tür abstellen?", "liability"),
        ("Hier, ein Paket", "service"),
        ("Hermes", "parcel"),
        ("Herms", "parcel"),
        ("D H L", "parcel"),
        ("UPS", "parcel"),
        ("Hallo", "visitor"),
        ("Nachnahme vor der Tür abstellen", "help"),
    ],
)
def test_rule(text, expected):
    assert lab.rule(text) == expected


@pytest.fixture(scope="module")
def tone():
    data = BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        samples = np.zeros(32000)
        samples[:8000] = 1000 * np.sin(np.arange(8000) * 0.2)
        wav.writeframes(samples.astype("<i2").tobytes())
    frames = lab.encoder(data.getvalue())
    for frame in frames:
        assert frame[:2] == b"\xff\xf1"
        assert frame[2] >> 6 == 1
        assert (frame[2] >> 2) & 15 == 8
        assert frame[3] >> 6 == 2
    return frames


class Door(Socket):
    def __init__(self, tone):
        super().__init__()
        self.tone = tone
        self.closed = False
        self.props["model"] = "T8200"

    def send(self, raw):
        super().send(raw)
        command = self.sent[-1]
        if command == "device.get_commands":
            for serial, state in [
                ("OTHER", True),
                ("PRIVATE", False),
                ("PRIVATE", True),
            ]:
                self.event("rings", serial)
                self.queue[-1]["event"]["state"] = state
        if command == "device.is_livestreaming":
            assert len(self.queue) == 1 or self.manual
        if command == "device.start_talkback":
            self.event("livestream audio data", data=[0])
        if command == "device.stop_talkback" and self.sent.count(command) == 1:
            self.event("livestream audio data", "OTHER", [0])
            for frame in self.tone:
                self.event("livestream audio data", data=list(frame))

    def __exit__(self, *args):
        self.closed = True


@pytest.fixture
def lab_run(monkeypatch, tmp_path, tone):
    doors = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EUFY_WS_URL", "SECRET")
    monkeypatch.setenv("EUFY_SERIAL", "PRIVATE")
    for name in ("HA_WS_URL", "HA_PIPELINE", "HA_TOKEN"):
        monkeypatch.setenv(name, "SECRET")
    monkeypatch.setattr(lab.time, "sleep", lambda _: None)
    monkeypatch.setattr("builtins.input", lambda _: "")

    def run(*options, busy=False, fail="", error=None, text="VERTRAULICH Nachnamen"):
        def connect(*args, **kwargs):
            ws = Door(tone)
            ws.manual = "--manual" in options
            ws.busy = busy
            ws.fail = fail
            doors.append(ws)
            return ws

        def recognize(pcm):
            assert 16000 < len(pcm) < 32000 * 1.6
            assert np.max(np.abs(np.frombuffer(pcm, "<i2"))) > 29000
            if error:
                raise error
            return text

        monkeypatch.setattr(lab, "connect", connect)
        monkeypatch.setattr(
            lab, "prepare", lambda _: ({"hello": tone[:2], "help": tone[:1]}, recognize)
        )
        monkeypatch.setattr(
            sys,
            "argv",
            ["lab", "--csv", "log.csv", "--tts", "ha", "--echo-ms", "0", *options],
        )
        lab.main()

    return run, doors


def rows():
    return list(csv.DictReader(Path("log.csv").read_text().splitlines()))


@pytest.mark.parametrize("shared", [True, False])
def test_dialog(lab_run, shared, capsys):
    run, doors = lab_run
    run("--runs", "2", busy=shared)
    assert len(doors) == len(rows()) == 2
    for door, row in zip(doors, rows(), strict=True):
        assert door.closed
        assert door.sent.count("device.start_livestream") == 1
        assert door.sent.count("device.stop_livestream") == int(not shared)
        assert door.sent.count("device.stop_talkback") == 2
        assert door.sent.count("device.talkback_audio_data") == 3
        assert row["trigger"] == "rings"
        assert row["shared"] == str(shared)
        assert row["rule"] == "help" and row["hit"] == "True"
        assert row["K_utc"].endswith("+00:00")
        assert float(row["speech_end"]) <= float(row["vad"]) <= float(row["stt"])
        assert float(row["speech_follow"]) >= 0
        assert not row["E_F"] and "text" not in row
    output = capsys.readouterr().out + Path("log.csv").read_text()
    assert all(s not in output for s in ("SECRET", "PRIVATE", "VERTRAULICH"))
    assert not list(Path().glob("*.wav"))


def test_debug(lab_run, capsys):
    run, _ = lab_run
    run("--manual", "--keep-text", "--debug-wav", "answer.wav")
    assert "Warnung" in capsys.readouterr().out
    assert rows()[0]["trigger"] == "manual"
    assert "VERTRAULICH" in rows()[0]["text"]
    for path in ("answer.wav", "log.csv"):
        assert Path(path).stat().st_mode & 0o777 == 0o600
    with wave.open("answer.wav") as wav:
        assert wav.getnchannels() == 1
    Path("log.csv").unlink()
    with pytest.raises(SystemExit):
        run("--debug-wav", "answer.wav")


@pytest.mark.parametrize("shared", [False, True])
def test_error(lab_run, shared):
    run, doors = lab_run
    with pytest.raises(lab.ProbeError):
        run(fail="device.talkback_audio_data", busy=shared)
    assert "device.stop_talkback" in doors[0].sent
    assert doors[0].closed
    assert doors[0].sent.count("device.stop_livestream") == int(not shared)
    assert rows()[0]["error"] == "device.talkback_audio_data abgelehnt"
    assert rows()[0]["failed_utc"]


def test_interrupt(lab_run):
    run, doors = lab_run
    with pytest.raises(KeyboardInterrupt):
        run(error=KeyboardInterrupt())
    assert doors[0].sent[-1] == "device.stop_livestream"
    assert doors[0].closed
    assert rows()[0]["error"] == "Abbruch"


def test_vad():
    row = {}
    vad = lab.Vad(row, 700, 0.01)
    assert not vad.feed(np.zeros(16000))
    assert not vad.feed(np.ones(1024) * 0.02)
    end = row["speech_end"]
    assert not vad.feed(np.zeros(11199))
    assert vad.feed(np.zeros(1))
    assert row["speech_end"] == end
    silent = lab.Vad({}, 700, 0.01)
    assert silent.feed(np.zeros(8 * lab.RATE))
    with pytest.raises(lab.ProbeError):
        silent.normalized()


def test_summary(capsys):
    lab.summarize([{"E_F": n} for n in range(1, 20)] + [{}], True)
    assert "E_F p50=10.000s p95=19.000s max=∞" in capsys.readouterr().out


def test_local_backends(monkeypatch):

    loads = []
    calls = []

    class Voice:
        @staticmethod
        def load(path):
            loads.append(path)
            return Voice()

        def synthesize_wav(self, text, wav):
            wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
            wav.writeframes(bytes(320))

    class Model:
        def __init__(self, name, **kwargs):
            assert kwargs["local_files_only"]
            loads.append(name)

        def transcribe(self, samples, **kwargs):
            calls.append(len(samples))
            return iter([SimpleNamespace(text="DHL")]), None

    monkeypatch.setitem(sys.modules, "piper_tts", SimpleNamespace(PiperVoice=Voice))
    monkeypatch.setitem(
        sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Model)
    )
    monkeypatch.setattr(lab, "encoder", lambda wav: [wav])
    frames, recognize = lab.prepare(
        SimpleNamespace(voice="voice", model="model", tts="local", stt="local")
    )
    assert set(frames) == set(lab.SENTENCES)
    assert all(f[0].startswith(b"RIFF") for f in frames.values())
    assert recognize(bytes(100)) == recognize(bytes(200)) == "DHL"
    assert calls == [16000, 50, 100]
    assert loads == ["voice", "model"]


@pytest.mark.parametrize("stage", ["stt", "tts", "error"])
def test_assist(stage, monkeypatch, capsys):

    monkeypatch.setenv("HA_WS_URL", "wss://example.invalid/api/websocket")
    monkeypatch.setenv("HA_TOKEN", "SECRET")
    monkeypatch.setenv("HA_PIPELINE", "pipeline")
    sent = []
    messages = iter(
        [
            {"type": "auth_required"},
            {"type": "auth_ok"},
            {"type": "result", "id": 1, "success": True},
            {
                "type": "event",
                "id": 1,
                "event": {
                    "type": "run-start",
                    "data": {"runner_data": {"stt_binary_handler_id": 9}},
                },
            },
            {
                "type": "event",
                "id": 1,
                "event": {
                    "type": "error" if stage == "error" else stage + "-end",
                    "data": {
                        "tts_output": {"url": "/api/tts_proxy/audio"},
                        "stt_output": {"text": "SECRET"},
                    },
                },
            },
        ]
    )

    class Assist(Socket):
        def recv(self, timeout):
            return json.dumps(next(messages))

        def send(self, data):
            sent.append(data if isinstance(data, bytes) else json.loads(data))

    class Audio:
        def __init__(self, host, port, timeout):
            assert host == "example.invalid"

        def request(self, method, path):
            assert (method, path) == ("GET", "/api/tts_proxy/audio")

        def getresponse(self):
            return SimpleNamespace(status=200, read=lambda _: b"sound")

        def close(self):
            pass

    monkeypatch.setattr(lab, "connect", lambda *a, **kw: Assist())
    monkeypatch.setattr(lab, "HTTPSConnection", Audio)
    monkeypatch.setattr(lab, "encoder", lambda audio: [audio])
    if stage == "error":
        with pytest.raises(lab.ProbeError):
            lab.assist("stt", b"data")
        return
    if stage == "stt":
        assert lab.assist("stt", bytes(1200)) == "SECRET"
        assert sent[2:] == [b"\x09" + bytes(1024), b"\x09" + bytes(176), b"\x09"]
    else:
        assert lab.assist("tts", "hello") == b"sound"
        assert len(sent) == 2
    assert sent[1]["type"] == "assist_pipeline/run"
    assert sent[1]["start_stage"] == sent[1]["end_stage"] == stage
    assert "SECRET" not in capsys.readouterr().out


def test_reject_foreign_tts():
    with pytest.raises(lab.ProbeError):
        lab.ha_audio("wss://example.invalid/api/websocket", "https://other.invalid")


def test_observer(monkeypatch):

    master, slave = os.openpty()
    with (
        os.fdopen(master, "wb", buffering=0) as writer,
        os.fdopen(slave, "rb") as reader,
    ):
        monkeypatch.setattr(sys, "stdin", reader)
        old = termios.tcgetattr(slave)
        row = {}
        with lab.observe(row, True):
            writer.write(b"bEfx")
            deadline = time.monotonic() + 1
            while "F_utc" not in row and time.monotonic() < deadline:
                time.sleep(0.005)
        assert row["B"] <= row["E"] <= row["F"]
        assert termios.tcgetattr(slave) == old


@pytest.mark.parametrize(
    ("echo", "event", "codec"),
    [
        (100, "livestream stopped", "AAC"),
        (0, "livestream stopped", "AAC"),
        (0, "livestream audio data", "NONE"),
        (0, "livestream audio data", "AAC"),
        (100, "livestream video data", "AAC"),
    ],
)
def test_bad_stream(echo, event, codec):

    ws = Socket()
    ws.queue.clear()
    ws.codec = codec
    ws.event(event)
    probe = lab.Probe(ws)
    probe.serial = "PRIVATE"
    with pytest.raises(lab.ProbeError):
        lab.listen(
            probe, SimpleNamespace(echo_ms=echo, silence_ms=700, threshold=0.01), {}
        )


def test_echo_discard_and_limit(tone, monkeypatch):

    ws = Socket()
    ws.queue.clear()
    ws.event("livestream audio data", data=None)
    probe = lab.Probe(ws)
    probe.serial = "PRIVATE"

    def receive(deadline):
        if ws.queue:
            return original(deadline)
        if "listen" not in row:
            for frame in tone[:6]:
                ws.event("livestream audio data", data=list(frame))
        raise TimeoutError

    original = probe.receive
    monkeypatch.setattr(probe, "receive", receive)
    row = {}
    assert lab.listen(
        probe, SimpleNamespace(echo_ms=300, silence_ms=700, threshold=0.01), row
    )
    assert row["limit"] is True


@pytest.mark.parametrize(
    "opts",
    [[], ["--tts", "ha", "--runs", "0"], ["--tts", "ha", "--observe"], ["--tts", "ha"]],
)
def test_cli_rejects(monkeypatch, tmp_path, opts):

    monkeypatch.setattr(sys, "stdin", StringIO())
    monkeypatch.setattr(sys, "argv", ["lab", "--csv", str(tmp_path), *opts])
    with pytest.raises(SystemExit):
        lab.main()


def test_ha_preparation(monkeypatch):

    monkeypatch.setattr(
        lab, "assist", lambda stage, value: b"tts" if stage == "tts" else "DHL"
    )
    monkeypatch.setattr(lab, "encoder", lambda audio: [audio])
    frames, recognize = lab.prepare(SimpleNamespace(stt="ha", tts="ha"))
    assert frames["hello"] == [b"tts"]
    assert recognize(b"pcm") == "DHL"


@pytest.mark.parametrize("data", [b"", b"invalid"])
def test_encoder_rejects_invalid_frames(monkeypatch, data):

    monkeypatch.setattr(
        lab.subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=data)
    )
    with pytest.raises(lab.ProbeError):
        lab.encoder(b"source")


def test_empty_stt(lab_run):
    run, doors = lab_run
    with pytest.raises(lab.ProbeError):
        run(text=" ")
    assert rows()[0]["hit"] == "False"
    assert doors[0].sent.count("device.start_talkback") == 1


def test_private_error(lab_run, capsys):
    run, _ = lab_run
    with pytest.raises(RuntimeError):
        run(error=RuntimeError("SECRET"))
    assert rows()[0]["error"] == "RuntimeError"
    assert "SECRET" not in Path("log.csv").read_text() + capsys.readouterr().out


def test_unknown_stream_status(lab_run):
    run, doors = lab_run
    with pytest.raises(lab.ProbeError):
        run(busy=None)
    assert doors[0].closed
    assert "device.start_livestream" not in doors[0].sent


def test_wait_across_idle_timeout():
    events = iter([None, {"state": True}])

    def receive(_deadline):
        if (event := next(events)) is None:
            raise TimeoutError
        return {"event": event}

    lab.trigger(
        SimpleNamespace(receive=receive, event=lambda msg, name: name == "rings"), False
    )


def test_no_serial(lab_run, monkeypatch):
    run, doors = lab_run
    monkeypatch.delenv("EUFY_SERIAL")
    with pytest.raises(lab.ProbeError):
        run()
    assert not doors


@pytest.mark.parametrize("reply", ["unexpected", "auth_invalid"])
def test_failed_auth(monkeypatch, reply):
    ws = Socket()
    ws.queue = [{"type": reply}]
    if reply == "auth_invalid":
        ws.queue.insert(0, {"type": "auth_required"})
    messages = []
    monkeypatch.setattr(ws, "send", messages.append)
    monkeypatch.setattr(lab, "connect", lambda *a, **kw: ws)
    for name in ("HA_WS_URL", "HA_PIPELINE", "HA_TOKEN"):
        monkeypatch.setenv(name, "SECRET")
    with pytest.raises(lab.ProbeError):
        lab.assist("stt", b"data")
    assert len(messages) == int(reply == "auth_invalid")
