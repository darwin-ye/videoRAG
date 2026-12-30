"""Split a transcript into overlapping, timestamped chunks for embedding."""

from dataclasses import dataclass
from typing import List

from app.models import Transcript


@dataclass(frozen=True)
class Chunk:
    """A stretch of one video's transcript. Times are in seconds."""
    video_id: str
    index: int
    start: float
    end: float
    text: str

    @property
    def id(self) -> str:
        return f"{self.video_id}:{self.index}"


def chunk_transcript(
    video_id: str,
    transcript: Transcript,
    chunk_seconds: float,
    overlap_seconds: float,
) -> List[Chunk]:
    """
    Slide a fixed time window over the words of a transcript.

    A word belongs to a window when it starts inside it. Each chunk keeps the
    start of its first word and the end of its last word, so its times describe
    speech, not the window. Windows without speech produce no chunk.
    """
    if chunk_seconds <= 0 or not 0 <= overlap_seconds < chunk_seconds:
        raise ValueError("need chunk_seconds > 0 and 0 <= overlap_seconds < chunk_seconds")

    words = sorted(transcript.words, key=lambda w: w.start)
    if not words:
        return []

    step = chunk_seconds - overlap_seconds
    last_start = words[-1].start
    chunks: List[Chunk] = []
    window_number = 0
    while True:
        window_start = window_number * step
        window_end = window_start + chunk_seconds
        inside = [w for w in words if window_start <= w.start < window_end]
        if inside:
            chunks.append(Chunk(
                video_id=video_id,
                index=len(chunks),
                start=inside[0].start,
                end=max(w.end for w in inside),
                text=" ".join(w.word for w in inside),
            ))
        # Stop once a window reaches the last word. Another window would only
        # repeat the overlap.
        if window_end > last_start:
            return chunks
        window_number += 1
