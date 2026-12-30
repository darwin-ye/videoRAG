"""The evaluation library, kept apart from the videos of the web app."""

import json
from pathlib import Path
from typing import Dict

from app.config import settings
from app.models import Transcript
from app.services.embeddings import LocalEmbedder
from app.services.vector_index import VectorIndex

ROOT = Path(__file__).parent
MEDIA_DIR = ROOT / "media"
TRANSCRIPT_DIR = ROOT / "transcripts"
INDEX_DIR = ROOT / "vector_index"
RESULTS_DIR = ROOT / "results"
QUESTIONS = ROOT / "questions.json"


def load_transcripts() -> Dict[str, Transcript]:
    return {
        p.stem: Transcript(**json.loads(p.read_text(encoding="utf-8")))
        for p in sorted(TRANSCRIPT_DIR.glob("*.json"))
    }


def build_index(transcripts: Dict[str, Transcript]) -> VectorIndex:
    index = VectorIndex(
        INDEX_DIR,
        LocalEmbedder(settings.EMBEDDING_MODEL),
        settings.EMBEDDING_MODEL,
        settings.CHUNK_SECONDS,
        settings.CHUNK_OVERLAP_SECONDS,
    )
    for video_id, transcript in transcripts.items():
        index.index_video(video_id, transcript)
    return index
