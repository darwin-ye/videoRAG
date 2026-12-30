"""Transcript search with Claude.

Approach A: Claude reads the full transcripts and picks the matching segments.
Approach B: a vector search picks parts of the transcripts, and Claude reads
only those.

Both approaches use the same model, prompt, line format and output schema. The
only difference is how much of the transcripts Claude sees.
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from anthropic import Anthropic
from pydantic import BaseModel

from app.config import settings
from app.models import LibrarySegment, SearchSegment, Transcript
from app.services.vector_index import RetrievedChunk, VectorIndex

logger = logging.getLogger(__name__)

TimeRange = Tuple[float, float]


class _ClaudeSegment(BaseModel):
    video: str
    start_time: float
    end_time: float
    text: str
    relevance_score: float
    reason: str


class _ClaudeAnswer(BaseModel):
    segments: List[_ClaudeSegment]


@dataclass
class LibraryResult:
    """Search result with the measurements the evaluation needs."""
    segments: List[LibrarySegment]
    input_tokens: int
    output_tokens: int
    retrieved: Optional[List[RetrievedChunk]] = None


class SearchService:
    """Search one transcript or a library of transcripts."""

    def __init__(self, client: Optional[Anthropic] = None):
        if client is None:
            if not settings.ANTHROPIC_API_KEY:
                raise ValueError("ANTHROPIC_API_KEY is not set")
            client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.client = client

    def search_segments(
        self, transcript: Transcript, query: str, max_results: int = 10
    ) -> List[SearchSegment]:
        """Approach A on a single video."""
        result = self.search_full({"video": transcript}, query, max_results)
        return [SearchSegment(**s.model_dump(exclude={"video_id"})) for s in result.segments]

    def search_full(
        self, transcripts: Dict[str, Transcript], query: str, max_results: int = 10
    ) -> LibraryResult:
        """Approach A: Claude reads every transcript in full."""
        lines = {vid: transcript_lines(t) for vid, t in transcripts.items()}
        return self._ask_claude(lines, query, max_results)

    def search_vector(
        self,
        transcripts: Dict[str, Transcript],
        index: VectorIndex,
        query: str,
        k: int,
        max_results: int = 10,
        context_seconds: float = 0,
    ) -> LibraryResult:
        """
        Approach B: Claude reads only the parts that vector search returns.

        context_seconds adds the transcript just before and after each part, so
        that an explanation longer than one chunk is less likely to be cut.
        """
        chunks = index.search(query, k, list(transcripts))
        if not chunks:
            return LibraryResult([], 0, 0, chunks)

        ranges: Dict[str, List[TimeRange]] = {}
        for chunk in chunks:
            ranges.setdefault(chunk.video_id, []).append(
                (chunk.start - context_seconds, chunk.end + context_seconds)
            )
        # Overlapping chunks are merged so that no line is sent twice. Going back
        # to the transcript also gives Claude finer timestamps than a chunk has.
        lines = {
            vid: transcript_lines(transcripts[vid], merge_ranges(ranges[vid]))
            for vid in sorted(ranges)
        }
        result = self._ask_claude(lines, query, max_results)
        result.retrieved = chunks
        return result

    def _ask_claude(
        self, lines: Dict[str, List[str]], query: str, max_results: int
    ) -> LibraryResult:
        # Short labels cost fewer tokens than UUIDs and are easier to copy.
        labels = {f"V{i}": vid for i, vid in enumerate(lines, start=1)}
        context = "\n\n".join(
            f'<transcript video="{label}">\n' + "\n".join(lines[vid]) + "\n</transcript>"
            for label, vid in labels.items()
        )
        response = self.client.messages.parse(
            model=settings.CLAUDE_MODEL,
            max_tokens=settings.CLAUDE_MAX_TOKENS,
            output_config={"effort": settings.CLAUDE_EFFORT},
            messages=[{"role": "user", "content": build_prompt(context, query, max_results)}],
            output_format=_ClaudeAnswer,
        )
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise RuntimeError(f"Claude returned no usable answer: {response.stop_reason}")

        segments = []
        for seg in response.parsed_output.segments:
            if seg.video not in labels or seg.end_time <= seg.start_time:
                logger.warning("Dropped invalid segment: %s", seg)
                continue
            segments.append(LibrarySegment(
                video_id=labels[seg.video], **seg.model_dump(exclude={"video"})
            ))
        segments.sort(key=lambda s: s.relevance_score, reverse=True)
        return LibraryResult(
            segments[:max_results], response.usage.input_tokens, response.usage.output_tokens
        )


def merge_ranges(ranges: List[TimeRange]) -> List[TimeRange]:
    """Merge overlapping or touching time ranges."""
    merged: List[TimeRange] = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def transcript_lines(
    transcript: Transcript, ranges: Optional[List[TimeRange]] = None
) -> List[str]:
    """Format a transcript as timestamped lines, optionally only inside ranges."""
    if transcript.utterances:
        spans = [(u.start, u.end, u.text) for u in transcript.utterances]
    else:
        spans = _group_words(transcript)
    if ranges is not None:
        spans = [
            s for s in spans if any(s[0] < end and s[1] > start for start, end in ranges)
        ]
    return [f"[{start:.1f}s - {end:.1f}s] {text}" for start, end, text in spans]


def _group_words(transcript: Transcript, seconds: float = 10) -> List[Tuple[float, float, str]]:
    """Group words into spans of about ten seconds."""
    groups: List[list] = []
    for word in transcript.words:
        if groups and word.start - groups[-1][0].start <= seconds:
            groups[-1].append(word)
        else:
            groups.append([word])
    return [(g[0].start, g[-1].end, " ".join(w.word for w in g)) for g in groups]


def build_prompt(context: str, query: str, max_results: int) -> str:
    return f"""Find the segments of these video transcripts that answer the user's query. Each line starts with its time range in seconds.

{context}

User query: "{query}"

Rules:
- Return at most {max_results} segments, most relevant first.
- Return only segments with a relevance score above 0.7, on a scale from 0 to 1. If nothing matches, return an empty list.
- video is the label of the transcript, for example "V1".
- Take start_time and end_time from the transcript lines. Cover the whole answer, but no more than needed.
- text is a short quote from the segment.
- reason says briefly why the segment matches."""
