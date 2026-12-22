from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any, Protocol

from ai_edge_litert.interpreter import Interpreter
from ai_edge_litert.schema_py_generated import ModelT
import flatbuffers  # type: ignore[import-untyped]
import numpy as np
from numpy.typing import NDArray

ROOT = Path(__file__).parent
YAMNET = "4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf"
RATE = 16000
WINDOW = 15600
HOP = 7680
THRESHOLDS = {"low": 0.30, "medium": 0.20, "high": 0.15}


@dataclass(frozen=True)
class Head:
    kernel: NDArray[np.int32]
    bias: int

    @classmethod
    def load(cls, data: Any) -> Head | None:
        """Accept exactly the quantized weights understood by classifier.js."""
        if not isinstance(data, dict) or data.get("model") != YAMNET:
            return None
        kernel, bias = data.get("kernel"), data.get("bias")
        if (
            type(bias) is not int
            or abs(bias) > 32767
            or not isinstance(kernel, list)
            or len(kernel) != 1024
            or not all(type(v) is int and abs(v) <= 127 for v in kernel)
            or not any(kernel)
        ):
            return None
        return cls(np.asarray(kernel, dtype=np.int32), bias)

    def predict(self, pooled: NDArray[np.int8]) -> float:
        # Tensor 115 has zero point -128. Match JS Math.round and the
        # quantization of YAMNet's dense and sigmoid layers (118/119).
        features = pooled.reshape(1024).astype(np.int32) + 128
        total = self.bias + int(features @ self.kernel)
        scale = 0.3471774756908417
        logit = math.floor(total * 0.0006104888743720949 / scale + 0.5)
        probability = 1 / (1 + math.exp(-max(-228, min(27, logit)) * scale))
        return min(255, math.floor(256 * probability + 0.5)) / 256


class LiteModel(Protocol):
    """The LiteRT wheel ships an unannotated interpreter."""

    def allocate_tensors(self) -> None: ...
    def set_tensor(self, index: int, value: NDArray[np.float32]) -> None: ...
    def invoke(self) -> None: ...
    def get_tensor(self, index: int) -> NDArray[Any]: ...


def _interpreter(model: bytes) -> LiteModel:
    # Expose just the pooled embedding alongside the original scores. This
    # lets LiteRT recycle intermediate tensors even with several cameras.
    graph: Any = ModelT.InitFromPackedBuf(model)  # type: ignore[no-untyped-call]
    graph.subgraphs[0].outputs = [120, 115]
    builder = flatbuffers.Builder(len(model))
    builder.Finish(graph.Pack(builder), file_identifier=b"TFL3")
    return Interpreter(  # type: ignore[no-untyped-call]
        model_content=bytes(builder.Output()), num_threads=1
    )


class Classifier:
    """One interpreter per stream. Never use tensor indices on another model."""

    def __init__(self, directory: Path = ROOT) -> None:
        model = (directory / "yamnet.tflite").read_bytes()
        if sha256(model).hexdigest() != YAMNET:
            raise ValueError("YAMNet checksum mismatch")
        self.base = Head.load(json.loads((directory / "cry.json").read_bytes()))
        self.model = _interpreter(model)
        self.model.allocate_tensors()

    def score(self, pcm: bytes, personal: Head | None) -> float:
        waveform = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
        waveform /= 32768
        self.model.set_tensor(0, waveform)
        self.model.invoke()
        if head := personal or self.base:
            return head.predict(self.model.get_tensor(115))
        # Original AudioSet rows when no compatible head is available.
        return float(self.model.get_tensor(120)[0, [20, 19, 21]].max())


class Detector:
    """Count separated hits in the same rolling interval as CaCryDetector."""

    def __init__(self, sensitivity: str, duration: int) -> None:
        self.threshold = THRESHOLDS[sensitivity]
        self.required = duration
        self.frames: deque[float] = deque(maxlen=2 * duration + 1)

    def detect(self, score: float) -> tuple[float, int] | None:
        self.frames.appendleft(score if self.threshold <= score <= 1 else 0)
        if not self.frames[0]:
            return None
        hits = []
        frames = iter(self.frames)
        for hit in frames:
            if hit:
                hits.append(hit)
                next(frames, None)
        if len(hits) < self.required:
            return None
        return min(hits), len(hits)
