from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager, nullcontext
import csv
from datetime import UTC, datetime
from difflib import get_close_matches
from http.client import HTTPConnection, HTTPSConnection
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import termios
import threading
import time
import tty
from typing import Any
from urllib.parse import urlsplit
import wave

import av
from eufy_talkback_probe import LIVE, START, TALK, Probe, ProbeError, stamp
import numpy as np
from websockets.sync.client import connect

RATE = 16000
SENTENCES = {
    "hello": (
        "Hallo, hier ist der KI-Türassistent. Wer ist da? Bitte sprechen Sie jetzt."
    ),
    "help": "Bitte warten Sie, ich hole jemanden.",
    "liability": "Die Haftung bei Verlust ist ungeklärt. Bitte warten Sie.",
    "service": "Für welchen Paketdienst liefern Sie?",
    "parcel": "Brauchen Sie eine Unterschrift?",
    "visitor": "Zu wem möchten Sie?",
}
SERVICES = {"dhl", "dpd", "gls", "hermes", "ups", "amazon"}
HELP = {"nachnahme", "nachname", "nachnamen", "unterschrift", "postident", "zoll"}


def rule(text: str) -> str:
    words = re.findall(r"[a-zäöüß]+", text.lower())
    phrase = " ".join(words)
    compact = phrase.replace(" ", "")
    if any(w in compact for w in HELP) or any(
        get_close_matches(w, HELP, n=1, cutoff=0.82) for w in words
    ):
        return "help"
    if re.search(r"\bvo[rn] (?:der |die )?t(?:ü|ue)r\b", phrase) and re.search(
        r"abstell|ableg|stell.*\bab\b", phrase
    ):
        return "liability"
    # Short acronyms require exact matches. "Hier" alone cannot identify Hermes.
    if (
        SERVICES.intersection(words)
        or re.search(r"\b(d h l|d p d|g l s|u p s)\b", phrase)
        or any(get_close_matches(w, ["hermes", "amazon"], cutoff=0.82) for w in words)
    ):
        return "parcel"
    if "paket" in compact or "liefer" in compact or "hier" in words:
        return "service"
    return "visitor"


def ha_audio(url: str, path: str) -> bytes:
    # Only the pipeline's relative audio URL, no redirects or bearer forwarding.
    target = urlsplit(url)
    if not path.startswith("/api/tts_proxy/") or target.scheme not in {"ws", "wss"}:
        raise ProbeError("TTS-Pfad")
    client = HTTPSConnection if target.scheme == "wss" else HTTPConnection
    with closing(client(target.hostname, target.port, timeout=10)) as conn:
        conn.request("GET", path)
        response = conn.getresponse()
        data = response.read(8_000_001)
        if response.status != 200 or not 0 < len(data) <= 8_000_000:
            raise ProbeError("TTS-Audio")
        return data


def assist(stage: str, value: str | bytes) -> Any:
    url = os.environ["HA_WS_URL"]
    command = {
        "id": 1,
        "type": "assist_pipeline/run",
        "start_stage": stage,
        "end_stage": stage,
        "pipeline": os.environ["HA_PIPELINE"],
        "input": {"sample_rate": RATE} if stage == "stt" else {"text": value},
    }
    with connect(url, proxy=None, open_timeout=5, close_timeout=2) as ws:
        if json.loads(ws.recv(timeout=5))["type"] != "auth_required":
            raise ProbeError("HA-Protokoll")
        ws.send(json.dumps({"type": "auth", "access_token": os.environ["HA_TOKEN"]}))
        if json.loads(ws.recv(timeout=5))["type"] != "auth_ok":
            raise ProbeError("HA-Anmeldung")
        ws.send(json.dumps(command))
        deadline = time.monotonic() + 15
        while (remaining := deadline - time.monotonic()) > 0:
            msg = json.loads(ws.recv(timeout=remaining))
            if msg.get("id") != 1:
                continue
            event = msg.get("event", {})
            kind = event.get("type")
            if msg.get("success") is False or kind in {"error", "run-end"}:
                raise ProbeError("HA-Pipeline")
            if kind == "run-start" and isinstance(value, bytes):
                prefix = bytes([event["data"]["runner_data"]["stt_binary_handler_id"]])
                for i in range(0, len(value), 1024):
                    ws.send(prefix + value[i : i + 1024])
                ws.send(prefix)
            if kind == f"{stage}-end":
                output = event["data"][f"{stage}_output"]
                if stage == "stt":
                    return output["text"]
                return ha_audio(url, output["url"])
    raise TimeoutError


def encoder(audio: bytes) -> list[bytes]:
    data = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-i",
            "pipe:0",
            "-af",
            "volume=1.5,alimiter=limit=0.95:level=false:latency=true",
            "-ar",
            "16000",
            "-ac",
            "2",
            "-c:a",
            "aac",
            "-profile:a",
            "aac_low",
            "-b:a",
            "64k",
            "-f",
            "adts",
            "pipe:1",
        ],
        env={"PATH": os.environ["PATH"]},
        input=audio,
        capture_output=True,
        check=True,
        timeout=15,
    ).stdout
    frames = []
    pos = 0
    while pos < len(data):
        size = (int.from_bytes(data[pos + 3 : pos + 6]) >> 5) & 8191
        if data[pos] != 255 or size < 7 or pos + size > len(data):
            raise ProbeError("ADTS")
        frames.append(data[pos : pos + size])
        pos += size
    if not 0 < len(frames) <= 30 * RATE // 1024:
        raise ProbeError("Ansagedauer")
    return frames


def prepare(
    args: argparse.Namespace,
) -> tuple[dict[str, list[bytes]], Callable[[bytes], str]]:
    if args.tts == "local":
        from piper_tts import PiperVoice

        voice = PiperVoice.load(args.voice)

        def speak(text: str) -> bytes:
            buffer = BytesIO()
            with wave.open(buffer, "wb") as wav:
                voice.synthesize_wav(text, wav)
            return buffer.getvalue()
    else:

        def speak(text: str) -> bytes:
            return assist("tts", text)

    frames = {name: encoder(speak(text)) for name, text in SENTENCES.items()}
    if args.stt == "ha":
        return frames, lambda pcm: assist("stt", pcm)

    from faster_whisper import WhisperModel

    model = WhisperModel(
        args.model, device="cpu", compute_type="int8", local_files_only=True
    )

    def recognize(pcm: bytes) -> str:
        samples = np.frombuffer(pcm, "<i2").astype(np.float32) / 32768
        segments, _ = model.transcribe(samples, language="de", beam_size=1)
        return " ".join(segment.text for segment in segments)

    recognize(bytes(RATE * 2))
    return frames, recognize


POINTS = [
    "ready",
    "connected",
    "K",
    "stream",
    "talk",
    "first",
    "last",
    "stopped",
    "listen",
    "audio",
    "speech_end",
    "vad",
    "stt",
    "second_talk",
    "follow",
    "final",
    "done",
    "failed",
    "B",
    "E",
    "F",
]
DIFFS = {
    "K_stream": ("K", "stream"),
    "K_talk": ("K", "talk"),
    "K_first": ("K", "first"),
    "last_listen": ("last", "listen"),
    "stopped_listen": ("stopped", "listen"),
    "speech_vad": ("speech_end", "vad"),
    "vad_stt": ("vad", "stt"),
    "speech_stt": ("speech_end", "stt"),
    "stt_follow": ("stt", "follow"),
    "speech_follow": ("speech_end", "follow"),
    "K_B": ("K", "B"),
    "E_F": ("E", "F"),
}


def mark(row: dict, key: str) -> None:
    row[key] = time.monotonic() - START
    row[key + "_utc"] = datetime.now(UTC).isoformat(timespec="microseconds")


@contextmanager
def observe(row: dict, enabled: bool) -> Iterator[None]:
    if not enabled:
        yield
        return
    fd = sys.stdin.fileno()
    stop = threading.Event()

    def keys() -> None:
        while not stop.is_set():
            if select.select([fd], [], [], 0.05)[0]:
                key = os.read(fd, 1).decode("ascii", "ignore").upper()
                if key in {"B", "E", "F"} and key not in row:
                    mark(row, key)
                    stamp("Marke", key)

    old = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    thread = threading.Thread(target=keys)
    try:
        thread.start()
        yield
    finally:
        stop.set()
        thread.join()
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def trigger(probe: Probe, manual: bool) -> None:
    if manual:
        input("Aktiver Dialog – Start mit Enter ")
        return
    stamp("Warte auf Klingeln")
    while True:
        try:
            msg = probe.receive(time.monotonic() + 60)
        except TimeoutError:
            continue
        if probe.event(msg, "rings") and msg["event"].get("state") is True:
            return


def play(probe: Probe, frames: list[bytes], row: dict, first: bool) -> None:
    with probe.stream("talkback"):
        mark(row, "talk" if first else "second_talk")
        due = time.monotonic()
        for i, frame in enumerate(frames):
            if time.monotonic() - due > 1:
                raise ProbeError("Talkback zu langsam")
            if i == 0:
                mark(row, "first" if first else "follow")
            if i == len(frames) - 1:
                mark(row, "last" if first else "final")
            probe.request("device.talkback_audio_data", buffer=list(frame))
            due += 1024 / RATE
            time.sleep(max(0, due - time.monotonic()))
        time.sleep(0.3)  # Drain the final frame before stopping talkback.


class Vad:
    """Energy gate on mono PCM. Retain the last active frame's arrival time."""

    def __init__(self, row: dict, silence_ms: int, threshold: float):
        self.row = row
        self.limit = silence_ms * RATE // 1000
        self.threshold = threshold
        self.quiet = 0
        self.samples = 0
        self.chunks = []

    def feed(self, samples: np.ndarray) -> bool:
        samples = samples[: 8 * RATE - self.samples]
        self.samples += len(samples)
        self.chunks.append(samples)
        if np.sqrt(np.mean(samples**2)) >= self.threshold:
            mark(self.row, "speech_end")
            self.quiet = 0
        else:
            self.quiet += len(samples)
        return self.samples >= 8 * RATE or (
            "speech_end" in self.row and self.quiet >= self.limit
        )

    def normalized(self) -> bytes:
        if "speech_end" not in self.row:
            raise ProbeError("Keine Sprache")
        audio = np.concatenate(self.chunks)
        return (audio * (30000 / np.max(np.abs(audio)))).astype("<i2").tobytes()


def listen(probe: Probe, args: argparse.Namespace, row: dict) -> bytes:
    codec = av.CodecContext.create("aac", "r")
    mono = av.AudioResampler(format="flt", layout="mono", rate=RATE)
    vad = Vad(row, args.silence_ms, args.threshold)
    pause = time.monotonic() + args.echo_ms / 1000
    while time.monotonic() < pause:
        try:
            msg = probe.receive(pause)
        except TimeoutError:
            break
        if probe.event(msg, "livestream stopped"):
            raise ProbeError("Stream beendet")
    mark(row, "listen")
    deadline = time.monotonic() + 8
    while True:
        try:
            msg = probe.receive(deadline)
        except TimeoutError:
            if "speech_end" not in row:
                raise ProbeError("Keine Sprache") from None
            row["limit"] = True
            break
        if probe.event(msg, "livestream stopped"):
            raise ProbeError("Stream beendet")
        if not probe.event(msg, "livestream audio data"):
            continue
        event = msg["event"]
        if event["metadata"]["audioCodec"] not in {"AAC", "AAC_LC"}:
            raise ProbeError("Codec")
        if "audio" not in row:
            mark(row, "audio")
        chunk = event["buffer"]["data"]
        if not isinstance(chunk, list):
            raise ProbeError("Audioformat")
        for packet in codec.parse(bytes(chunk)):
            for frame in codec.decode(packet):
                for part in mono.resample(frame):
                    if vad.feed(part.to_ndarray().ravel()):
                        row["limit"] = vad.samples >= 8 * RATE
                        mark(row, "vad")
                        return vad.normalized()
    mark(row, "vad")
    return vad.normalized()


def private(path: Path, mode: str, **kwargs: Any) -> Any:
    return open(path, mode, opener=lambda p, f: os.open(p, f, 0o600), **kwargs)


def dialog(
    args: argparse.Namespace, row: dict, frames: dict, recognize: Callable
) -> None:
    with connect(
        os.environ["EUFY_WS_URL"],
        proxy=None,
        max_size=16_000_000,
        open_timeout=5,
        close_timeout=3,
    ) as ws:
        probe = Probe(ws)
        serial = os.environ["EUFY_SERIAL"]
        if not (LIVE | TALK) <= probe.inventory(serial):
            raise ProbeError("Gerät")
        mark(row, "connected")
        trigger(probe, args.manual)
        mark(row, "K")
        with observe(row, args.observe):
            shared = probe.request("device.is_livestreaming")["livestreaming"]
            row["shared"] = shared is True
            # A second WS client must subscribe explicitly. Disconnect only
            # this client on exit when another viewer already owned the stream.
            if shared is True:
                probe.request("device.start_livestream", wait="livestream started")
            elif shared is not False:
                raise ProbeError("Streamstatus")
            with nullcontext() if shared else probe.stream("livestream"):
                mark(row, "stream")
                play(probe, frames["hello"], row, True)
                mark(row, "stopped")
                pcm = listen(probe, args, row)
                text = recognize(pcm).strip()
                mark(row, "stt")
                row["hit"] = bool(text)
                if not text:
                    raise ProbeError("Keine Erkennung")
                if args.keep_text:
                    row["text"] = "'" + text
                row["rule"] = rule(text)
                play(probe, frames[row["rule"]], row, False)
            mark(row, "done")
            if args.observe and "F" not in row:
                time.sleep(1)
    if args.debug_wav:
        with private(args.debug_wav, "xb") as file, wave.open(file, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "NONE"))
            wav.writeframes(pcm)


def quantile(values: list[float], q: float) -> str:
    value = values[math.ceil(q * len(values)) - 1]
    return "∞" if math.isinf(value) else f"{value:.3f}s"


def summarize(rows: list[dict], observe_keys: bool) -> None:
    for name in DIFFS:
        if not observe_keys and name in {"K_B", "E_F"}:
            continue
        values = sorted(row.get(name, math.inf) for row in rows)
        if values:
            print(
                name,
                *(
                    f"{label}={quantile(values, q)}"
                    for label, q in (("p50", 0.5), ("p95", 0.95), ("max", 1))
                ),
            )


def series(args: argparse.Namespace) -> None:
    required = ["EUFY_WS_URL", "EUFY_SERIAL"]
    if "ha" in (args.stt, args.tts):
        required.extend(["HA_WS_URL", "HA_TOKEN", "HA_PIPELINE"])
    if not all(os.getenv(name) for name in required):
        raise ProbeError("Umgebungsvariablen fehlen")
    frames, recognize = prepare(args)
    ready = {
        "trigger": "manual" if args.manual else "rings",
        "stt_backend": args.stt,
        "tts_backend": args.tts,
    }
    mark(ready, "ready")
    fields = [
        "run",
        "trigger",
        "stt_backend",
        "tts_backend",
        "shared",
        "limit",
        "hit",
        "rule",
        "error",
    ]
    for key in POINTS:
        fields.extend([key, key + "_utc"])
    fields.extend(DIFFS)
    if args.keep_text:
        fields.append("text")
    rows = []
    with private(args.csv, "x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        try:
            for number in range(1, args.runs + 1):
                row = dict(ready, run=number, hit=False)
                stamp("Durchgang", number)
                try:
                    dialog(args, row, frames, recognize)
                except KeyboardInterrupt:
                    row["error"] = "Abbruch"
                    raise
                except Exception as exc:
                    row["error"] = (
                        str(exc) if isinstance(exc, ProbeError) else type(exc).__name__
                    )
                    raise
                finally:
                    if "error" in row:
                        mark(row, "failed")
                    for name, (a, b) in DIFFS.items():
                        if a in row and b in row and row[b] >= row[a]:
                            row[name] = round(row[b] - row[a], 6)
                    writer.writerow(row)
                    file.flush()
                    rows.append({k: row[k] for k in DIFFS if k in row})
        finally:
            summarize(rows, args.observe)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Aktives T8200-Dialoglabor mit Aufnahme und Lautsprecherausgabe"
    )
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument(
        "--manual", action="store_true", help="Aktiven Versuch per Enter auslösen"
    )
    parser.add_argument("--observe", action="store_true", help="Tasten B, E und F")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--stt", choices=("local", "ha"), default="local")
    parser.add_argument("--model", default="small")
    parser.add_argument("--tts", choices=("local", "ha"), default="local")
    parser.add_argument("--voice", type=Path)
    parser.add_argument("--echo-ms", type=int, default=300)
    parser.add_argument("--silence-ms", type=int, default=700)
    parser.add_argument("--threshold", type=float, default=0.01)
    parser.add_argument("--keep-text", action="store_true")
    parser.add_argument("--debug-wav", type=Path)
    args = parser.parse_args()
    if args.tts == "local" and not args.voice:
        parser.error("--voice für Piper angeben")
    if (
        args.runs < 1
        or not 0 <= args.echo_ms <= 3000
        or not 1 <= args.silence_ms <= 8000
        or not 0 < args.threshold < 1
    ):
        parser.error("Messparameter prüfen")
    if args.observe and not sys.stdin.isatty():
        parser.error("--observe erfordert ein Terminal")
    if args.csv.exists():
        parser.error("CSV existiert")
    if args.debug_wav:
        if args.runs != 1 or args.debug_wav.exists() or args.debug_wav == args.csv:
            parser.error("Debug-WAV nur für einen Lauf mit neuem Dateinamen")
        stamp("Warnung – Besucher-Audio wird lokal gespeichert!")
    if args.keep_text:
        stamp("Warnung – CSV enthält das Transkript!")
    stamp("Aktiver Versuch mit Aufnahme und Lautsprecherausgabe")
    series(args)


if __name__ == "__main__":
    try:
        main()
    except ProbeError as error:
        raise SystemExit(str(error)) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except Exception as error:  # noqa: BLE001 - never expose backend details
        raise SystemExit(f"Labor abgebrochen ({type(error).__name__})") from None
