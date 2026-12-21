from __future__ import annotations

# /// script
# requires-python = ">=3.12"
# dependencies = ["ai-edge-litert==2.5.0", "numpy==2.5.5", "scipy==1.18.1", "soundfile==0.14.0"]
# ///
# Benchmark only. With Node on PATH, run uv run --python 3.12 scripts/measure_babyphone.py
import csv
from io import BytesIO
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen
from zipfile import ZipFile

from ai_edge_litert.interpreter import Interpreter
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "history/471"
CARDS = ROOT / "custom_components/chatassistant/cards"
MODEL = CARDS / "babyphone/yamnet.tflite"
ESC = (
    "https://raw.githubusercontent.com/karolpiczak/ESC-50/"
    "33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6/"
)
GROUPS = ("crying_baby", "dog", "laughing", "vacuum_cleaner", "coughing")


def download(name: str, url: str) -> Path:
    path = CACHE / name
    if not path.exists():
        with urlopen(url, timeout=90) as response:
            path.write_bytes(response.read())
    return path


def recordings():
    # ESC-50, Karol J. Piczak (CC BY-NC 3.0). Never ship recordings.
    CACHE.mkdir(parents=True, exist_ok=True)
    with download("esc50.csv", ESC + "meta/esc50.csv").open() as meta:
        for row in csv.DictReader(meta):
            if row["category"] in GROUPS:
                name = Path(row["filename"]).name
                audio, rate = sf.read(download(name, ESC + "audio/" + name))
                yield row["category"], resample_poly(audio, 16000, rate)

    # Free Spoken Digit Dataset v1.0.10 (CC BY-SA 4.0), concatenated digits.
    url = (
        "https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/"
        "zip/refs/tags/v1.0.10"
    )
    with ZipFile(download("digits.zip", url)) as archive:
        names = sorted(
            n for n in archive.namelist() if "/recordings/" in n and n.endswith(".wav")
        )
        for i in range(40):
            parts = [sf.read(BytesIO(archive.read(n)))[0] for n in names[i::40][:25]]
            audio = resample_poly(np.concatenate(parts), 2, 1)
            assert len(audio) >= 80000
            yield "speech", audio[:80000]


def measure():
    with ZipFile(MODEL) as archive:
        labels = archive.read("yamnet_label_list.txt").decode().splitlines()
    indices = [
        labels.index(c) for c in ("Baby cry, infant cry", "Crying, sobbing", "Whimper")
    ]
    model = Interpreter(model_path=str(MODEL), num_threads=1)
    model.allocate_tensors()
    source = model.get_input_details()[0]["index"]
    output = model.get_output_details()[0]["index"]
    for group, audio in recordings():
        frames = []
        for start in range(0, 64001, 8000):
            samples = audio[start : start + 16000].astype(np.float32)
            model.set_tensor(source, samples[:15600])
            model.invoke()
            scores = model.get_tensor(output).flatten()[indices]
            frames.append([float(np.sqrt(np.mean(samples**2))), *scores.tolist()])
        yield group, frames


# Replay identical scores through the original and current card. One RMS
# value per frame suffices to reproduce the gate without transferring PCM.
REPLAY = """
const fs = require('node:fs');
const card = fs.readFileSync('custom_components/chatassistant/cards/chatassistant-card.js', 'utf8');
const detector = card.slice(card.indexOf('class CaNoiseDetector'), card.indexOf('class CaCryMonitor'));
const Cry = Function(detector + '\\nreturn CaCryDetector;')();
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
const results = {};
for (const mode of ['before', 'low', 'medium', 'high']) {
  const counts = results[mode] = { calls: 0 };
  for (const [group, frames] of data) {
    const cry = new Cry({ sensitivity: 60, duration: 2, cooldown: 60, cry_sensitivity: mode });
    let last = false, alert = false;
    for (let i = 0; i < frames.length; i += mode === 'before' ? 2 : 1) {
      const [rms, baby, sob, whimper] = frames[i];
      if (mode === 'before') {
        // beta fed0cc64: two consecutive 1 s windows, sensitivity 60.
        const loud = rms >= 0.01;
        if (loud) counts.calls++;
        const hit = loud && Math.max(baby, sob) >= 0.30;
        if (last && hit) alert = true;
        last = hit;
      } else {
        const loud = cry.loud([rms]);
        if (loud) counts.calls++;
        if (cry.classify(loud ? Math.max(baby, sob, whimper) : 0, i * 500)) alert = true;
      }
    }
    counts[group] = (counts[group] || 0) + Number(alert);
  }
}
console.table(results);
"""

if __name__ == "__main__":
    subprocess.run(
        ["node", "-e", REPLAY],
        input=json.dumps(list(measure())),
        text=True,
        cwd=ROOT,
        check=True,
    )
