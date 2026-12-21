from __future__ import annotations

# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "ai-edge-litert==2.5.0", "numpy==2.5.5", "scipy==1.18.1", "soundfile==0.14.0"
# ]
# ///
# With Node on PATH: uv run --python 3.12 tools/train_babyphone.py
# Add --measure to evaluate the shipped JSON separately, without fitting.
import argparse
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile

from ai_edge_litert.interpreter import Interpreter
import numpy as np
from scipy.optimize import minimize
from scipy.signal import resample_poly
from scipy.special import expit
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "history/472"
ASSETS = ROOT / "custom_components/chatassistant/cards/babyphone"
MODEL = ASSETS / "yamnet.tflite"
HEAD = ASSETS / "cry.json"
DIGEST = "4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf"
ESC = (
    "https://raw.githubusercontent.com/karolpiczak/ESC-50/"
    "33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6/"
)
TEST = {
    "crying_baby",
    "dog",
    "laughing",
    "vacuum_cleaner",
    "coughing",
    "cat",
    "clock_alarm",
}
BABY = 20


def download(name: str, url: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if path.exists():
        return path
    for attempt in range(3):
        try:
            with urlopen(url, timeout=120) as response:
                data = response.read()
            break
        except OSError:
            if attempt == 2:
                raise
            sleep(2**attempt)
    path.write_bytes(data)
    return path


def read_audio(file):
    audio, rate = sf.read(file, always_2d=True)
    return resample_poly(audio.mean(axis=1), 16000, rate).astype(np.float32)


def esc(test: bool):
    with download("esc50.csv", ESC + "meta/esc50.csv").open() as meta:
        rows = list(csv.DictReader(meta))
    held_out = {r["src_file"] for r in rows if r["category"] in TEST}
    for row in rows:
        group = row["category"]
        if (group in TEST) != test:
            continue
        # Only the CC BY subset may enter training.
        # Two rooster sources have individual Sampling+ notices.
        if not test and (
            row["esc10"] != "True"
            or row["src_file"] in held_out
            or row["src_file"] in {"40730", "96460"}
        ):
            continue
        name = Path(row["filename"]).name
        yield group, read_audio(download(name, ESC + "audio/" + name))


def hard_negatives():
    # FSD50K and ESC both draw from Freesound. Exclude every ESC source ID,
    # including other excerpts of a test recording, before selecting clips.
    with download("esc50.csv", ESC + "meta/esc50.csv").open() as meta:
        excluded = {row["src_file"] for row in csv.DictReader(meta)}
    base = "https://zenodo.org/api/records/4060432/files/FSD50K."
    with ZipFile(download("fsd.zip", base + "metadata.zip/content")) as archive:
        info = json.loads(archive.read("FSD50K.metadata/dev_clips_info_FSD50K.json"))
    with ZipFile(download("gt.zip", base + "ground_truth.zip/content")) as archive:
        rows = archive.read("FSD50K.ground_truth/dev.csv").decode().splitlines()
    groups = {
        label: [] for label in ("Meow", "Bark", "Cough", "Music", "Cat", "Laughter")
    }
    for row in csv.DictReader(rows):
        key = row["fname"]
        if key in excluded or info[key]["license"] != (
            "http://creativecommons.org/publicdomain/zero/1.0/"
        ):
            continue
        for label, keys in groups.items():
            if label in row["labels"].split(","):
                keys.append(key)
                break
    mirror = (
        "https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/"
        "ccf1acaff12f3f4a4c10052dddafbb6d22152c9b/clips/dev/"
    )
    for keys in groups.values():
        for key in keys[:48]:
            audio = read_audio(download(f"fsd{key}.wav", mirror + key + ".wav"))
            yield False, np.pad(audio[:80000], (0, max(0, 16000 - len(audio))))


def training():
    cry = download(
        "cry.zip",
        "https://codeload.github.com/gveres/donateacry-corpus/zip/"
        "6baf5aca0460964ad072653585837f968a87c2af",
    )
    with ZipFile(cry) as archive:
        for name in sorted(archive.namelist()):
            if name.endswith(".wav"):
                yield True, read_audio(BytesIO(archive.read(name)))

    speech = download(
        "speech.zip",
        "https://storage.googleapis.com/download.tensorflow.org/data/"
        "mini_speech_commands.zip",
    )
    with ZipFile(speech) as archive:
        for name in sorted(archive.namelist()):
            if name.startswith("mini_speech_commands/") and name.endswith(".wav"):
                audio = read_audio(BytesIO(archive.read(name)))
                yield False, np.pad(audio, (0, max(0, 16000 - len(audio))))

    for _, audio in esc(False):
        yield False, audio
    yield from hard_negatives()


def frames(model, audio, step):
    for start in range(0, len(audio) - 15999, step):
        samples = audio[start : start + 16000]
        model.set_tensor(model.get_input_details()[0]["index"], samples[:15600])
        model.invoke()
        yield float(np.sqrt(np.mean(samples**2))), model.get_tensor(120).flatten()


def embeddings(recordings):
    model = Interpreter(
        model_path=str(MODEL), experimental_preserve_all_tensors=True, num_threads=1
    )
    model.allocate_tensors()
    scale, zero = model.get_tensor_details()[115]["quantization"]
    for positive, audio in recordings:
        for rms, scores in frames(model, audio, 16000):
            if rms < 0.005:
                continue
            embedding = (model.get_tensor(115).flatten().astype(float) - zero) * scale
            yield positive, embedding, scores[19:22]


def evaluation():
    yield from esc(True)
    # Same 40 concatenations as scripts/measure_babyphone.py.
    digits = download(
        "digits.zip",
        "https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/"
        "zip/refs/tags/v1.0.10",
    )
    with ZipFile(digits) as archive:
        names = sorted(
            n for n in archive.namelist() if "/recordings/" in n and n.endswith(".wav")
        )
        for i in range(40):
            parts = [sf.read(BytesIO(archive.read(n)))[0] for n in names[i::40][:25]]
            audio = resample_poly(np.concatenate(parts), 2, 1)
            assert len(audio) >= 80000
            yield "speech", audio[:80000].astype(np.float32)


REPLAY = """
const fs = require('node:fs');
const dir = 'custom_components/chatassistant/cards/';
const card = fs.readFileSync(dir + 'chatassistant-card.js', 'utf8');
const detector = card.slice(card.indexOf('class CaNoiseDetector'),
                            card.indexOf('class CaCryMonitor'));
const Cry = Function(detector + '\\nreturn CaCryDetector;')();
const recordings = JSON.parse(fs.readFileSync(0, 'utf8'));
const results = {};
for (const mode of ['low', 'medium', 'high']) {
  const counts = results[mode] = {};
  for (const [group, frames] of recordings) {
    const cry = new Cry({duration: 2, cooldown: 60, cry_sensitivity: mode});
    const alert = frames.some(([rms, score], i) =>
      cry.classify(cry.loud([rms]) ? score : 0, i * 500));
    counts[group] = (counts[group] || 0) + Number(alert);
  }
}
console.table(results);
"""


def measure(head=None):
    data = bytearray(MODEL.read_bytes())
    if head:
        assert head["model"] == DIGEST
        start = 3652 + BABY * 1024
        data[start : start + 1024] = np.array(head["kernel"], dtype=np.int8).tobytes()
        offset = 1556 + BABY * 4
        data[offset : offset + 4] = head["bias"].to_bytes(4, "little", signed=True)
    model = Interpreter(model_content=bytes(data), num_threads=1)
    model.allocate_tensors()
    recordings = []
    for group, audio in evaluation():
        scores = [
            (rms, float(s[BABY] if head else max(s[19:22])))
            for rms, s in frames(model, audio, 8000)
        ]
        assert len(scores) == 9
        recordings.append((group, scores))
    print("cry.json" if head else "#471", flush=True)
    subprocess.run(
        ["node", "-e", REPLAY],
        input=json.dumps(recordings),
        text=True,
        cwd=ROOT,
        check=True,
    )


def fit(labels, features, scores):
    # Clip-level labels include pauses. Ignore uncertain positive windows
    # without even weak evidence of crying in the original network.
    keep = ~labels | (scores.max(axis=1) >= 0.02)
    x = features[keep]
    y = labels[keep].astype(float)
    print(f"Training: {int(y.sum())} positive, {int((1 - y).sum())} negative")
    model = Interpreter(model_path=str(MODEL), num_threads=1)
    model.allocate_tensors()
    details = model.get_tensor_details()
    scale = details[116]["quantization"][0]
    bias_scale = details[117]["quantization"][0]
    data = MODEL.read_bytes()
    assert data.index(model.get_tensor(116).tobytes()) == 3652
    assert data.index(model.get_tensor(117).tobytes()) == 1556

    # Anchor the fit to infant cry. Contrast with laughter (adult and
    # baby) to distinguish these similar vocalizations from crying.
    rows = model.get_tensor(116).astype(float) * scale
    prior = rows[BABY] + 0.25 * (rows[BABY] - rows[[13, 14]].mean(axis=0))
    # Prioritize the few hard negatives over easy speech and silence.
    weights = np.where(y, 1.0, 1.0 + 1000 * scores[keep].max(axis=1))
    weights /= weights.sum()

    def loss(params):
        delta = params[:-1]
        logits = x @ (prior + delta) + params[-1]
        error = weights * (expit(logits) - y)
        penalty = 0.01
        value = weights @ (np.logaddexp(0, logits) - y * logits)
        grad = np.r_[x.T @ error, error.sum()] + penalty * params
        return value + penalty * (params @ params) / 2, grad

    result = minimize(loss, np.zeros(1025), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    kernel = np.rint((prior + result.x[:-1]) / scale).clip(-127, 127)
    # Calibrate on training positives alone. Aim for 80% frame recall at
    # medium, allowing pauses within the recording-level detection window.
    logits = x[y == 1] @ (kernel * scale)
    intercept = np.log(0.2 / 0.8) - np.quantile(logits, 0.2)
    bias = round(float(intercept) / bias_scale)
    assert abs(bias) <= 32767
    return {"model": DIGEST, "kernel": kernel.astype(int).tolist(), "bias": bias}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    if sha256(MODEL.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected YAMNet model")
    if args.measure:
        measure()
        measure(json.loads(HEAD.read_text()))
    else:
        head = fit(*map(np.array, zip(*embeddings(training()), strict=True)))
        HEAD.write_text(json.dumps(head, separators=(",", ":")) + "\n")
