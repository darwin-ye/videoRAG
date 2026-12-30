"""Data models for Video RAG application."""

from typing import List, Optional
from pydantic import BaseModel, Field


class VideoUploadResponse(BaseModel):
    """Response model for video upload."""
    video_id: str
    filename: str
    duration: Optional[float] = None
    size: int
    status: str


class TranscriptWord(BaseModel):
    """Model for a single word with timestamp."""
    word: str
    start: float
    end: float
    confidence: float


class TranscriptUtterance(BaseModel):
    """Model for an utterance (sentence/phrase)."""
    speaker: int
    start: float
    end: float
    text: str


class Transcript(BaseModel):
    """Model for complete transcript."""
    text: str
    words: List[TranscriptWord]
    utterances: Optional[List[TranscriptUtterance]] = None


class TranscribeRequest(BaseModel):
    """Request model for transcription."""
    video_id: str
    language: str = "en"


class TranscribeResponse(BaseModel):
    """Response model for transcription."""
    video_id: str
    transcript_id: str
    status: str
    transcript: Optional[Transcript] = None


class SearchSegment(BaseModel):
    """Model for a search result segment."""
    text: str
    start_time: float
    end_time: float
    relevance_score: float
    reason: str


class QueryRequest(BaseModel):
    """Request model for segment query."""
    video_id: str
    query: str
    max_results: int = 10


class QueryResponse(BaseModel):
    """Response model for query."""
    video_id: str
    query: str
    segments: List[SearchSegment]
    total_matches: int


class LibrarySegment(SearchSegment):
    """A search result segment that says which video it is from."""
    video_id: str


class LibraryQueryRequest(BaseModel):
    """Request model for a search across all indexed videos."""
    query: str
    max_results: int = Field(default=10, ge=1, le=50)


class LibraryQueryResponse(BaseModel):
    """Response model for a search across all indexed videos."""
    query: str
    segments: List[LibrarySegment]
    total_matches: int
