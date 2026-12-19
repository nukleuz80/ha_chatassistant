from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any
import wave

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

LIVE = {"start_livestream", "stop_livestream"}
TALK = {"start_talkback", "stop_talkback"}


START = time.monotonic()


def stamp(*fields: object) -> None:
    utc = datetime.now(UTC).isoformat(timespec="milliseconds")
    print(utc, f"+{time.monotonic() - START:.3f}s", *fields, flush=True)


class ProbeError(Exception):
    """Only fixed, non-sensitive messages may be shown."""


class Probe:
    def __init__(self, socket: Any) -> None:
        self.socket = socket
        self.sequence = 0
        self.serial = ""

    def receive(self, deadline: float) -> dict[str, Any]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        return json.loads(self.socket.recv(timeout=remaining))

    def request(self, command: str, *, wait: str = "", **kwargs: Any) -> dict[str, Any]:
        self.sequence += 1
        key = str(self.sequence)
        if command.startswith("device."):
            kwargs["serialNumber"] = self.serial
        if command != "device.talkback_audio_data":
            stamp(command)
        self.socket.send(json.dumps(dict(command=command, messageId=key, **kwargs)))
        deadline = time.monotonic() + 12
        result = None
        # The server can send the start event before the command result.
        while result is None or wait:
            message = self.receive(deadline)
            if message["type"] == "result" and message["messageId"] == key:
                if message["success"] is not True:
                    raise ProbeError(f"{command} abgelehnt")
                if command != "device.talkback_audio_data":
                    stamp(command, "bestätigt")
                result = message["result"]
            elif wait and self.event(message, wait):
                stamp(wait)
                wait = ""
        return result

    def event(self, message: dict[str, Any], name: str) -> bool:
        event = message.get("event", {})
        return (
            message["type"] == "event"
            and event.get("source") == "device"
            and event.get("serialNumber") == self.serial
            and event.get("event") == name
        )

    def inventory(self, selected: str) -> set[str]:
        version = self.receive(time.monotonic() + 5)
        schema = min(21, int(version["maxSchemaVersion"]))
        if version["type"] != "version" or schema < max(
            13, version["minSchemaVersion"]
        ):
            raise ProbeError("Kein gemeinsames Schema ab 13")
        self.request("set_api_schema", schemaVersion=schema)
        stamp(f"Schema {schema}")
        devices = self.request("start_listening")["state"]["devices"]
        for index, serial in enumerate(devices, 1):
            if selected and selected != serial:
                continue
            self.serial = serial
            props = self.request("device.get_properties")["properties"]
            commands = set(self.request("device.get_commands")["commands"])
            model = str(props.get("model"))
            firmware = str(props.get("softwareVersion"))
            stamp(
                index,
                model if re.fullmatch(r"T[A-Z0-9]{4}", model) else "?",
                firmware if re.fullmatch(r"[0-9.]{1,16}", firmware) else "?",
                {
                    k: props[k]
                    for k in ("enabled", "microphone", "speaker")
                    if isinstance(props.get(k), bool)
                },
                sorted(commands & (LIVE | TALK | {"quick_response"})),
            )
            if selected:
                if props.get("speaker") is False:
                    commands -= TALK
                return commands
        if selected or not devices:
            raise ProbeError("Kein passendes Gerät")
        return set()

    @contextmanager
    def stream(self, kind: str) -> Iterator[None]:
        start = time.monotonic()
        try:
            self.request(f"device.start_{kind}", wait=f"{kind} started")
            stamp(f"{kind} bereit nach {time.monotonic() - start:.2f} s")
            yield
        finally:
            # Even a timed-out start may have reached the server. Stops are
            # scoped to the requesting WS client by eufy-security-ws.
            self.request(f"device.stop_{kind}", wait=f"{kind} stopped")

    def listen(self, seconds: int) -> bytes:
        deadline = time.monotonic() + seconds
        audio = bytearray()
        while True:
            try:
                message = self.receive(deadline)
            except TimeoutError:
                break
            if self.event(message, "livestream stopped"):
                raise ProbeError("Stream unterbrochen")
            if self.event(message, "livestream audio data"):
                event = message["event"]
                codec = event["metadata"]["audioCodec"]
                if codec not in {"AAC", "AAC_LC"}:
                    raise ProbeError("Empfangs-Codec nicht unterstützt")
                if not audio:
                    stamp(
                        f"Empfang {codec} nach {seconds + time.monotonic() - deadline:.2f} s"
                    )
                chunk = event["buffer"]["data"]
                if not isinstance(chunk, list):
                    raise ProbeError("Ungültiger Audiopuffer")
                audio.extend(bytes(chunk))
                if len(audio) > 4_000_000:
                    raise ProbeError("Zu viele Audiodaten")
        if not audio:
            raise ProbeError("Keine Audioframes empfangen")
        stamp("Empfang beendet")
        return bytes(audio)

    def say(self, frames: list[bytes]) -> None:
        deadline = time.monotonic()
        stamp("Erster Sendeframe")
        for frame in frames:
            if time.monotonic() - deadline > 1:
                raise ProbeError("Talkback zu langsam")
            self.request("device.talkback_audio_data", buffer=list(frame))
            deadline += 1024 / 16000
            time.sleep(max(0, deadline - time.monotonic()))
        stamp("Sendeframes abgeschlossen")
        time.sleep(0.3)


def convert(data: bytes, source: str, target: str) -> bytes:
    return subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-f",
            source,
            "-i",
            "pipe:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            *(
                ["-c:a", "aac", "-profile:a", "aac_low", "-b:a", "16k"]
                if target == "adts"
                else ["-c:a", "pcm_s16le"]
            ),
            "-f",
            target,
            "pipe:1",
        ],
        input=data,
        capture_output=True,
        check=True,
        timeout=15,
    ).stdout


def encode(path: Path) -> list[bytes]:
    if path.stat().st_size > 16_000_000:
        raise ProbeError("WAV zu groß")
    with wave.open(str(path)) as wav:
        if not 0 < wav.getnframes() <= 30 * wav.getframerate():
            raise ProbeError("WAV muss 0–30 Sekunden lang sein")
    data = convert(path.read_bytes(), "wav", "adts")
    frames = []
    pos = 0
    while pos < len(data):
        header = data[pos : pos + 7]
        size = (int.from_bytes(header[3:6]) >> 5) & 0x1FFF
        if header[:1] != b"\xff" or size < 7 or pos + size > len(data):
            raise ProbeError("Ungültiges ADTS")
        frames.append(data[pos : pos + size])
        pos += size
    if not frames:
        raise ProbeError("Keine Sendeframes")
    return frames


def describe_adts(audio: bytes) -> None:
    """Read the sampling frequency index and channel configuration before resampling."""
    rates = (
        96000,
        88200,
        64000,
        48000,
        44100,
        32000,
        24000,
        22050,
        16000,
        12000,
        11025,
        8000,
        7350,
    )
    if len(audio) < 7 or audio[0] != 0xFF or audio[1] & 0xF6 != 0xF0:
        stamp("Kein ADTS-Header am Anfang")
        return
    index = (audio[2] >> 2) & 15
    layout = ((audio[2] & 1) << 2) | (audio[3] >> 6)
    rate = rates[index] if index < len(rates) else "?"
    stamp(f"ADTS · {rate} Hz · Kanalkonfiguration {layout}")


def save(audio: bytes, path: Path) -> None:
    describe_adts(audio)
    pcm = convert(audio, "aac", "s16le")
    if not pcm:
        raise ProbeError("Keine dekodierbaren Audiodaten")
    with (
        open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as file,
        wave.open(file, "wb") as wav,
    ):
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(pcm)


def main() -> None:
    parser = argparse.ArgumentParser(description="Eufy WS · standardmäßig nur lesen")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--listen", type=int, choices=range(1, 31), metavar="SEK")
    mode.add_argument("--say", type=Path, metavar="WAV")
    parser.add_argument("--output", type=Path, default=Path("probe.wav"))
    args = parser.parse_args()
    selected = os.getenv("EUFY_SERIAL", "")
    if (args.say or args.listen) and not selected:
        parser.error("Audio erfordert EUFY_SERIAL")
    if args.listen and args.output.exists():
        parser.error("Ausgabedatei existiert bereits")
    if args.say:
        stamp("WAV kodieren")
    frames = encode(args.say) if args.say else []
    stamp("Verbinden")
    with connect(
        os.environ["EUFY_WS_URL"],
        proxy=None,
        max_size=16_000_000,
        open_timeout=5,
        close_timeout=3,
    ) as socket:
        stamp("Verbunden")
        probe = Probe(socket)
        commands = probe.inventory(selected)
        if not (args.listen or frames):
            return
        if not LIVE <= commands or (frames and not TALK <= commands):
            raise ProbeError("Erforderliche Befehle fehlen")
        if probe.request("device.is_livestreaming")["livestreaming"] is not False:
            raise ProbeError("Stream belegt")
        with probe.stream("livestream"):
            if frames:
                with probe.stream("talkback"):
                    probe.say(frames)
            else:
                audio = probe.listen(args.listen)
    if args.listen:
        save(audio, args.output)
        stamp("WAV gespeichert")


if __name__ == "__main__":
    try:
        main()
    except ProbeError as error:
        raise SystemExit(str(error)) from None
    except (
        OSError,
        EOFError,
        ValueError,
        LookupError,
        TypeError,
        wave.Error,
        WebSocketException,
        subprocess.SubprocessError,
    ) as error:
        raise SystemExit(f"Probe abgebrochen ({type(error).__name__})") from None
