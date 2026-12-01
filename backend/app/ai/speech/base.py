"""Speech recognition and pronunciation assessment interfaces.

Not yet implemented: Al Ramsa does not fabricate speech-recognition results. These
interfaces define where a self-hosted engine (e.g. whisper.cpp fine-tuned on
consented Emirati recordings) will plug in. Until then the frontend offers
record-and-compare self-assessment only (the learner hears their own recording
next to the reference audio); nothing is scored automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Transcript:
    text: str
    confidence: float
    engine: str


@dataclass
class PronunciationScore:
    overall: float
    per_word: list[tuple[str, float]]
    engine: str


class SpeechRecognizer(Protocol):
    def available(self) -> bool: ...
    def transcribe(self, audio: bytes, mime: str, language: str = "ar-AE") -> Transcript: ...


class PronunciationAssessor(Protocol):
    def available(self) -> bool: ...
    def assess(self, audio: bytes, mime: str, reference_text: str) -> PronunciationScore: ...


class NotConfiguredRecognizer:
    def available(self) -> bool:
        return False

    def transcribe(self, audio: bytes, mime: str, language: str = "ar-AE") -> Transcript:
        raise NotImplementedError("Speech recognition is not configured in this Al Ramsa build.")
