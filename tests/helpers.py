"""Shared test helpers. Nothing here calls a paid API or downloads a model."""

import re
from typing import List

from app.models import Transcript, TranscriptUtterance, TranscriptWord

VOCABULARY = ["solar", "panel", "whale", "ocean", "bread", "oven"]


class KeywordEmbedder:
    """Deterministic embedding: one dimension per known word, plus a constant."""

    def embed_passages(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        tokens = re.findall(r"[a-z]+", text.lower())
        return [float(tokens.count(word)) for word in VOCABULARY] + [0.1]


def spoken(text: str, start: float = 0.0, step: float = 1.0) -> Transcript:
    """Build a transcript with one word every `step` seconds."""
    words = [
        TranscriptWord(word=w, start=start + i * step, end=start + i * step + step / 2, confidence=1)
        for i, w in enumerate(text.split())
    ]
    return Transcript(text=text, words=words)


def utterances(*spans) -> Transcript:
    """Build a transcript from (start, end, text) spans, with words spread evenly."""
    words, utts = [], []
    for start, end, text in spans:
        tokens = text.split()
        step = (end - start) / len(tokens)
        words += [
            TranscriptWord(word=w, start=start + i * step, end=start + (i + 1) * step, confidence=1)
            for i, w in enumerate(tokens)
        ]
        utts.append(TranscriptUtterance(speaker=0, start=start, end=end, text=text))
    return Transcript(text=" ".join(s[2] for s in spans), words=words, utterances=utts)
