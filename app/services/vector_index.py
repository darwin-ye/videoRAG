"""Persistent vector index of transcript chunks, stored in Chroma."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.models import Transcript
from app.services.chunking import chunk_transcript
from app.services.embeddings import Embedder


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk returned by a vector search. Higher similarity is better."""
    video_id: str
    start: float
    end: float
    text: str
    similarity: float


class VectorIndex:
    """Chunks, embeds, stores and retrieves transcripts of many videos."""

    def __init__(
        self,
        path: Path,
        embedder: Embedder,
        model_name: str,
        chunk_seconds: float,
        overlap_seconds: float,
    ):
        self.embedder = embedder
        self.chunk_seconds = chunk_seconds
        self.overlap_seconds = overlap_seconds
        client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )
        # Vectors from different models or chunk sizes must not mix, so each
        # combination has its own collection.
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", model_name.split("/")[-1]).strip("-")
        self.collection = client.get_or_create_collection(
            name=f"{slug}-{chunk_seconds:g}s-{overlap_seconds:g}s",
            configuration={"hnsw": {"space": "cosine"}},
            embedding_function=None,
        )

    def index_video(self, video_id: str, transcript: Transcript) -> int:
        """Index one video, replacing its earlier chunks. Returns the chunk count."""
        chunks = chunk_transcript(
            video_id, transcript, self.chunk_seconds, self.overlap_seconds
        )
        # Embed first: if it fails, the earlier chunks are still in place.
        vectors = self.embedder.embed_passages([c.text for c in chunks]) if chunks else []
        self.collection.delete(where={"video_id": video_id})
        if chunks:
            self.collection.add(
                ids=[c.id for c in chunks],
                embeddings=vectors,
                documents=[c.text for c in chunks],
                metadatas=[
                    {"video_id": c.video_id, "start": c.start, "end": c.end} for c in chunks
                ],
            )
        return len(chunks)

    def search(
        self, query: str, k: int, video_ids: Optional[List[str]] = None
    ) -> List[RetrievedChunk]:
        """Return the k chunks closest to the query, best first."""
        count = self.collection.count()
        if count == 0 or video_ids == []:
            return []
        result = self.collection.query(
            query_embeddings=[self.embedder.embed_query(query)],
            n_results=min(k, count),
            where={"video_id": {"$in": video_ids}} if video_ids else None,
            include=["documents", "metadatas", "distances"],
        )
        return [
            RetrievedChunk(
                video_id=meta["video_id"],
                start=meta["start"],
                end=meta["end"],
                text=text,
                similarity=1.0 - distance,
            )
            for text, meta, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    def count(self) -> int:
        return self.collection.count()
