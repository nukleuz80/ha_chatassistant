from __future__ import annotations

import json
import shutil
import sys
import wave

import eufy_talkback_probe as probe
import pytest


class Socket:
    def __init__(self):
        self.queue = [
            {"type": "version", "minSchemaVersion": 0, "maxSchemaVersion": 21}
        ]
        self.sent = []
        self.props = {"model": "T8134", "name": "PRIVATE", "speaker": True}
        self.busy = False
        self.fail = ""
        self.omit = ""
        self.audio = []
        self.commands = probe.LIVE | probe.TALK
        self.codec = "AAC"

    def send(self, raw):
        request = json.loads(raw)
        command = request["command"]
        self.sent.append(command)
        if command.startswith("device."):
            assert request["serialNumber"] == "PRIVATE"
        if command == "set_api_schema":
            assert request["schemaVersion"] == 21
        result = {
            "start_listening": {"state": {"devices": ["PRIVATE"]}},
            "device.get_properties": {"properties": self.props},
            "device.get_commands": {"commands": sorted(self.commands)},
            "device.is_livestreaming": {"livestreaming": self.busy},
        }.get(command, {})
        if command == "device.start_livestream":
            self.event("livestream started")
        self.queue.append(
            {
                "type": "result",
                "messageId": request["messageId"],
                "success": command != self.fail,
                "result": result,
            }
        )
        if command.startswith("device.stop_"):
            self.event(command.removeprefix("device.stop_") + " stopped")
        if command == "device.start_talkback":
            self.event("talkback started")
        if command == "device.talkback_audio_data":
            assert bytes(request["buffer"])[0] == 255
        if command == "device.start_livestream":
            self.event("livestream audio data", "OTHER")
            for frame in self.audio:
                self.event("livestream audio data", data=list(frame))

    def event(self, name, serial="PRIVATE", data=None):
        if name == self.omit:
            return
        self.queue.append(
            {
                "type": "event",
                "event": {
                    "source": "device",
                    "event": name,
                    "serialNumber": serial,
                    "metadata": {"audioCodec": self.codec},
                    "buffer": {"type": "Buffer", "data": data},
                },
            }
        )

    def recv(self, timeout):
        if not self.queue:
            raise TimeoutError
        return json.dumps(self.queue.pop(0))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


@pytest.fixture
def socket(monkeypatch, tmp_path):
    ws = Socket()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("EUFY_WS_URL", "mock")
    monkeypatch.setenv("EUFY_SERIAL", "PRIVATE")
    monkeypatch.setattr(probe, "connect", lambda *a, **kw: ws)
    return ws


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["probe", *args])
    probe.main()


def test_read_only(socket, monkeypatch, capsys):
    monkeypatch.delenv("EUFY_SERIAL")
    run(monkeypatch)
    assert socket.sent == [
        "set_api_schema",
        "start_listening",
        "device.get_properties",
        "device.get_commands",
    ]
    out = capsys.readouterr().out
    assert "PRIVATE" not in out and "start_talkback" in out and "+00:00" in out


@pytest.mark.parametrize(
    "args",
    [
        ["--listen", "0"],
        ["--listen", "31"],
        ["--say", "x", "--listen", "1"],
        ["--listen", "1"],
        ["--say", "x"],
    ],
)
def test_guard(socket, monkeypatch, args):
    monkeypatch.delenv("EUFY_SERIAL")
    with pytest.raises(SystemExit):
        run(monkeypatch, *args)
    assert not socket.sent


@pytest.mark.parametrize("case", ["unknown", "busy", "disabled", "missing", "schema"])
def test_no_start(socket, monkeypatch, case):
    monkeypatch.setattr(probe, "encode", lambda path: [b"\xff"])
    if case == "unknown":
        monkeypatch.setenv("EUFY_SERIAL", "OTHER")
    if case == "busy":
        socket.busy = True
    if case == "disabled":
        socket.props["speaker"] = False
    if case == "missing":
        socket.commands = set()
    if case == "schema":
        socket.queue[0]["maxSchemaVersion"] = 12
    with pytest.raises(probe.ProbeError):
        run(monkeypatch, "--say", "file")
    assert "device.start_livestream" not in socket.sent


@pytest.mark.parametrize("failure", ["", "device.talkback_audio_data"])
def test_play(socket, monkeypatch, failure):
    monkeypatch.setattr(probe, "encode", lambda path: [b"\xff"])
    socket.fail = failure
    if failure:
        with pytest.raises(probe.ProbeError):
            run(monkeypatch, "--say", "file")
    else:
        run(monkeypatch, "--say", "file")
    assert socket.sent[-4:] == [
        "device.start_talkback",
        "device.talkback_audio_data",
        "device.stop_talkback",
        "device.stop_livestream",
    ]


@pytest.mark.parametrize("codec", ["NONE", "AAC"])
def test_listen_failure(socket, monkeypatch, codec, tmp_path):
    if codec == "NONE":
        socket.audio = [b"abc"]
    socket.codec = codec
    with pytest.raises(probe.ProbeError):
        run(monkeypatch, "--listen", "1")
    assert socket.sent[-1] == "device.stop_livestream"
    assert not (tmp_path / "probe.wav").exists()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg fehlt")
def test_roundtrip(socket, monkeypatch, tmp_path):
    path = tmp_path / "test.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(b"\x00\x01\x00\xff" * 1600)
    socket.audio = probe.encode(path)
    run(monkeypatch, "--listen", "2")
    with wave.open("probe.wav") as wav:
        assert wav.getframerate() == 16000 and wav.getnframes() >= 3200
    assert (tmp_path / "probe.wav").stat().st_mode & 0o777 == 0o600
    with pytest.raises(SystemExit):
        run(monkeypatch, "--listen", "2")


def test_deadline(socket):
    with pytest.raises(TimeoutError):
        probe.Probe(socket).receive(0)


def test_interrupted(socket):
    client = probe.Probe(socket)
    client.serial = "PRIVATE"
    socket.queue.clear()
    socket.event("livestream stopped")
    with pytest.raises(probe.ProbeError):
        client.listen(2)


@pytest.mark.parametrize("data", [b"", b"bad"])
def test_invalid_audio(monkeypatch, tmp_path, data):
    path = tmp_path / "input.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(b"\0\0")
    monkeypatch.setattr(probe, "convert", lambda *_args: data)
    with pytest.raises(probe.ProbeError):
        probe.encode(path)
    if not data:
        with pytest.raises(probe.ProbeError):
            probe.save(b"", tmp_path / "empty.wav")


def test_input_limits(tmp_path):
    path = tmp_path / "input.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(b"")
    with pytest.raises(probe.ProbeError):
        probe.encode(path)
    with path.open("wb") as file:
        file.truncate(16000001)
    with pytest.raises(probe.ProbeError):
        probe.encode(path)


@pytest.mark.parametrize("event", ["talkback started", "talkback stopped"])
def test_missing_event_still_releases_stream(socket, monkeypatch, event):
    socket.omit = event
    monkeypatch.setattr(probe, "encode", lambda path: [b"\xff"])
    with pytest.raises(TimeoutError):
        run(monkeypatch, "--say", "file")
    assert socket.sent[-2:] == ["device.stop_talkback", "device.stop_livestream"]
    if event == "talkback started":
        assert "device.talkback_audio_data" not in socket.sent


def test_malformed_buffer(socket):
    client = probe.Probe(socket)
    client.serial = "PRIVATE"
    socket.queue.clear()
    socket.event("livestream audio data", data=42)
    with pytest.raises(probe.ProbeError):
        client.listen(1)


def test_input_rate_before_resampling(capsys):
    probe.describe_adts(bytes.fromhex("ff f1 50 40 02 1f fc"))
    assert "44100 Hz · Kanalkonfiguration 1" in capsys.readouterr().out
