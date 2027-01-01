"""Speech-to-text backends."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from typing import Protocol

from btm.audio.tts import Clip
from btm.errors import BackendUnavailable


@dataclass(frozen=True)
class Transcript:
    text: str
    confidence: float
    backend: str
    simulated: bool


class SpeechToText(Protocol):
    name: str
    simulated: bool

    def transcribe(self, clip: Clip) -> Transcript: ...


class EchoASR:
    """STUB: returns the text the stub TTS was given, optionally degraded.

    ``degradation`` drops or garbles a deterministic share of tokens to model
    how a code-switched utterance survives ASR. It is a simulation of error
    rates, not a measurement of any real recogniser.
    """

    name = "stub-echo"
    simulated = True

    def __init__(self, degradation: float = 0.0, salt: str = "btm") -> None:
        self.degradation = degradation
        self.salt = salt

    def transcribe(self, clip: Clip) -> Transcript:
        text = clip.source_text
        if self.degradation > 0:
            text = _degrade(text, self.degradation, f"{self.salt}|{clip.path.name}")
        confidence = round(1.0 - self.degradation, 3)
        return Transcript(text=text, confidence=confidence, backend=self.name, simulated=True)


class WhisperCppASR:
    """Real backend: whisper.cpp CLI when installed."""

    name = "whisper.cpp"
    simulated = False

    def __init__(self, model_path: str, binary: str = "whisper-cli") -> None:
        found = shutil.which(binary) or shutil.which("whisper-cpp")
        if found is None:
            raise BackendUnavailable("whisper-cli/whisper-cpp not found on PATH")
        self.binary: str = found
        self.model_path = model_path

    def transcribe(self, clip: Clip) -> Transcript:
        result = subprocess.run(
            [self.binary, "-m", self.model_path, "-f", str(clip.path), "-nt", "-otxt"],
            check=True,
            capture_output=True,
            text=True,
        )
        text = result.stdout.strip()
        return Transcript(text=text, confidence=float("nan"), backend=self.name, simulated=False)


def _degrade(text: str, rate: float, salt: str) -> str:
    out: list[str] = []
    for index, token in enumerate(text.split()):
        digest = hashlib.sha256(f"{salt}|{index}|{token}".encode()).digest()
        draw = digest[0] / 255.0
        if draw < rate / 2:
            continue
        if draw < rate:
            out.append(token[:-1] + "*" if len(token) > 3 else token)
            continue
        out.append(token)
    return " ".join(out)
