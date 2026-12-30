import pytest

from app.services.vector_index import VectorIndex
from tests.helpers import KeywordEmbedder, spoken


def open_index(path, chunk=10, overlap=2):
    return VectorIndex(path, KeywordEmbedder(), "test/keyword-model", chunk, overlap)


@pytest.fixture
def index(tmp_path):
    index = open_index(tmp_path)
    index.index_video("energy", spoken("intro " * 20 + "solar panel solar panel"))
    index.index_video("sea", spoken("whale ocean whale ocean"))
    index.index_video("baking", spoken("bread oven bread oven"))
    return index


def test_finds_the_right_video_and_time(index):
    best = index.search("solar panel", k=1)[0]
    assert best.video_id == "energy"
    assert best.start <= 20 and best.end >= 23
    assert best.similarity > 0.9


def test_results_are_ordered_and_limited_to_k(index):
    results = index.search("whale", k=3)
    assert len(results) == 3
    assert results[0].video_id == "sea"
    assert [r.similarity for r in results] == sorted((r.similarity for r in results), reverse=True)


def test_k_larger_than_index(index):
    assert len(index.search("whale", k=1000)) == index.count()


def test_video_filter(index):
    assert {r.video_id for r in index.search("solar", 10, ["sea", "baking"])} == {"sea", "baking"}
    assert index.search("solar", 10, []) == []


def test_reindex_replaces_old_chunks(index):
    index.index_video("energy", spoken("bread"))
    results = index.search("solar", k=100)
    assert [r.text for r in results if r.video_id == "energy"] == ["bread"]


def test_index_survives_reopening(index, tmp_path):
    assert open_index(tmp_path).count() == index.count() > 0


def test_other_chunk_settings_use_a_separate_collection(index, tmp_path):
    assert open_index(tmp_path, chunk=20).count() == 0


def test_empty_index(tmp_path):
    assert open_index(tmp_path / "new").search("solar", 5) == []
