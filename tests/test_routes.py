import os

import pytest
from fastapi.testclient import TestClient

# The routes module creates its API clients on import, which needs some key.
os.environ.setdefault("DEEPGRAM_API_KEY", "test")
os.environ.setdefault("ANTHROPIC_API_KEY", "test")

from app.routes import video  # noqa: E402
from app.services.search import SearchService  # noqa: E402
from app.services.vector_index import VectorIndex  # noqa: E402
from main import app  # noqa: E402
from tests.helpers import KeywordEmbedder, utterances  # noqa: E402
from tests.test_search import FakeClaude  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    for video_id, text in {"energy": "a solar panel", "sea": "whale in the ocean"}.items():
        (transcripts / f"{video_id}.json").write_text(utterances((0, 10, text)).model_dump_json())
    index = VectorIndex(tmp_path / "index", KeywordEmbedder(), "keyword", 45, 15)
    monkeypatch.setattr(video.settings, "TRANSCRIPT_DIR", transcripts)
    monkeypatch.setattr(video, "get_vector_index", lambda: index)
    monkeypatch.setattr(
        video, "search_service", SearchService(FakeClaude([("V1", 0, 10, 0.9)])))
    return TestClient(app)


def test_index_then_search_across_videos(client):
    assert client.post("/api/index").json() == {"energy": 1, "sea": 1}
    body = client.post("/api/search", json={"query": "whale"}).json()
    assert body["total_matches"] == 1
    assert body["segments"][0]["video_id"] in {"energy", "sea"}


def test_single_video_query_still_works(client):
    body = client.post("/api/query", json={"video_id": "sea", "query": "whale"}).json()
    assert body["segments"][0]["end_time"] == 10
