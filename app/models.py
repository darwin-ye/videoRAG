"""Data models for Video RAG application."""

from typing import List, Optional
from pydantic import BaseModel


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
