from types import SimpleNamespace

import pytest

from app.services.search import SearchService, merge_ranges, transcript_lines
from app.services.vector_index import VectorIndex
from tests.helpers import KeywordEmbedder, spoken, utterances


class FakeClaude:
    """Records the prompt and returns fixed segments."""

    def __init__(self, segments=(), stop_reason="end_turn"):
        self.segments, self.stop_reason, self.prompts = segments, stop_reason, []
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, *, messages, output_format, **_):
        self.prompts.append(messages[0]["content"])
        answer = output_format(segments=[
            dict(video=v, start_time=s, end_time=e, text="t", relevance_score=r, reason="r")
            for v, s, e, r in self.segments
        ])
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            parsed_output=answer,
            usage=SimpleNamespace(input_tokens=100, output_tokens=10),
        )


LIBRARY = {
    "energy": utterances((0, 10, "welcome to the show"), (200, 210, "a solar panel makes power")),
    "sea": utterances((0, 10, "the whale lives in the ocean"), (300, 310, "thanks for watching")),
}


@pytest.fixture
def index(tmp_path):
    index = VectorIndex(tmp_path, KeywordEmbedder(), "keyword", 45, 15)
    for video_id, transcript in LIBRARY.items():
        index.index_video(video_id, transcript)
    return index


def test_merge_ranges():
    assert merge_ranges([(30, 75), (0, 45), (100, 110)]) == [(0, 75), (100, 110)]


def test_lines_inside_ranges_only():
    assert transcript_lines(LIBRARY["energy"], [(205, 230)]) == [
        "[200.0s - 210.0s] a solar panel makes power"
    ]


def test_lines_without_utterances_keep_every_word():
    lines = transcript_lines(spoken(" ".join(f"w{i}" for i in range(25))))
    assert " ".join(line.split("] ")[1] for line in lines).split() == [f"w{i}" for i in range(25)]


def test_full_search_sends_everything_and_maps_labels():
    claude = FakeClaude([("V2", 0, 10, 0.8), ("V1", 200, 210, 0.9)])
    result = SearchService(claude).search_full(LIBRARY, "q")
    assert "welcome to the show" in claude.prompts[0] and "thanks for watching" in claude.prompts[0]
    assert [s.video_id for s in result.segments] == ["energy", "sea"]  # best score first


def test_vector_search_sends_only_retrieved_parts(index):
    claude = FakeClaude([("V1", 200, 210, 0.9)])
    result = SearchService(claude).search_vector(LIBRARY, index, "solar panel", k=1)
    assert "solar panel makes power" in claude.prompts[0]
    assert "whale" not in claude.prompts[0] and "welcome" not in claude.prompts[0]
    assert result.segments[0].video_id == "energy"
    assert len(result.retrieved) == 1


def test_vector_search_on_empty_index_does_not_call_claude(tmp_path):
    claude = FakeClaude()
    empty = VectorIndex(tmp_path, KeywordEmbedder(), "keyword", 45, 15)
    assert SearchService(claude).search_vector(LIBRARY, empty, "solar", k=5).segments == []
    assert claude.prompts == []


def test_unknown_labels_and_reversed_times_are_dropped():
    claude = FakeClaude([("V9", 0, 10, 0.9), ("V1", 10, 5, 0.9)])
    assert SearchService(claude).search_full(LIBRARY, "q").segments == []


def test_truncated_answer_raises():
    with pytest.raises(RuntimeError, match="max_tokens"):
        SearchService(FakeClaude(stop_reason="max_tokens")).search_full(LIBRARY, "q")


def test_context_adds_the_lines_around_a_retrieved_part(index):
    claude = FakeClaude()
    SearchService(claude).search_vector(
        LIBRARY, index, "solar panel", k=1, context_seconds=200)
    assert "solar panel makes power" in claude.prompts[0]
    assert "welcome to the show" in claude.prompts[0]  # same video, 190 seconds earlier
    assert "whale" not in claude.prompts[0]  # other videos stay out
