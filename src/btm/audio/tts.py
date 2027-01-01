"""Text-to-speech backends."""

from __future__ import annotations

import hashlib
import shutil
import struct
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from btm.errors import BackendUnavailable
from btm.types import Lang


@dataclass(frozen=True)
class Clip:
    path: Path
    duration_s: float
    backend: str
    is_speech: bool
    source_text: str


class TextToSpeech(Protocol):
    name: str
    is_speech: bool

    def synthesize(self, text: str, lang: Lang, out_dir: Path, clip_id: str) -> Clip: ...


class DeterministicTTS:
    """STUB: writes a tone pattern, not speech.

    Each token contributes a short tone whose frequency comes from its hash, so
    the clip is deterministic and differs per utterance. It is explicitly not
    intelligible audio; it exists so the pipeline can be exercised offline and
    so the report can say plainly that no acoustic claim is being made.
    """

    name = "stub-tones"
    is_speech = False
    sample_rate = 16000

    def synthesize(self, text: str, lang: Lang, out_dir: Path, clip_id: str) -> Clip:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{clip_id}.wav"
        tokens = text.split() or [""]
        frames = bytearray()
        for token in tokens:
            digest = hashlib.sha256(f"{lang.value}|{token}".encode()).digest()
            freq = 220 + (digest[0] % 60) * 10
            count = int(self.sample_rate * 0.08)
            for i in range(count):
                value = int(8000 * _sine(2 * 3.141592653589793 * freq * i / self.sample_rate))
                frames += struct.pack("<h", value)
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(self.sample_rate)
            handle.writeframes(bytes(frames))
        duration = len(tokens) * 0.08
        (out_dir / f"{clip_id}.txt").write_text(text, encoding="utf-8")
        return Clip(path=path, duration_s=duration, backend=self.name, is_speech=False,
                    source_text=text)


class EspeakTTS:
    """Real backend: espeak-ng when installed."""

    name = "espeak-ng"
    is_speech = True

    def __init__(self, binary: str = "espeak-ng") -> None:
        found = shutil.which(binary)
        if found is None:
            raise BackendUnavailable(f"{binary} not found on PATH")
        self.binary: str = found

    def synthesize(self, text: str, lang: Lang, out_dir: Path, clip_id: str) -> Clip:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{clip_id}.wav"
        voice = "hi" if lang is Lang.HI_EN else "en"
        subprocess.run(
            [self.binary, "-v", voice, "-w", str(path), text],
            check=True,
            capture_output=True,
        )
        (out_dir / f"{clip_id}.txt").write_text(text, encoding="utf-8")
        with wave.open(str(path), "rb") as handle:
            duration = handle.getnframes() / float(handle.getframerate())
        return Clip(path=path, duration_s=duration, backend=self.name, is_speech=True,
                    source_text=text)


def _sine(phase: float) -> float:
    import math

    return math.sin(phase)


def available() -> dict[str, bool]:
    return {
        "espeak-ng": shutil.which("espeak-ng") is not None,
        "piper": shutil.which("piper") is not None,
        "whisper-cli": shutil.which("whisper-cli") is not None,
        "whisper-cpp": shutil.which("whisper-cpp") is not None,
    }
