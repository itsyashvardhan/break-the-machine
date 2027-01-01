"""Glue between the corpus and the audio backends."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from btm.audio.asr import SpeechToText
from btm.audio.tts import Clip, TextToSpeech
from btm.types import Lang


@dataclass(frozen=True)
class AudioResult:
    transcript: str
    clip: Clip | None
    asr_backend: str
    tts_backend: str
    simulated: bool
    degradation: float


class AudioPipeline:
    def __init__(
        self,
        tts: TextToSpeech,
        asr: SpeechToText,
        workdir: Path,
        degradation: float = 0.0,
    ) -> None:
        self.tts = tts
        self.asr = asr
        self.workdir = workdir
        self.degradation = degradation

    @property
    def simulated(self) -> bool:
        return bool(getattr(self.asr, "simulated", True) or not getattr(self.tts, "is_speech", False))

    def roundtrip(self, text: str, lang: Lang, clip_id: str) -> AudioResult:
        clip = self.tts.synthesize(text, lang, self.workdir, clip_id)
        transcript = self.asr.transcribe(clip)
        return AudioResult(
            transcript=transcript.text,
            clip=clip,
            asr_backend=transcript.backend,
            tts_backend=clip.backend,
            simulated=self.simulated,
            degradation=self.degradation,
        )
