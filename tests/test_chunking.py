import pytest

from app.models import Transcript
from app.services.chunking import chunk_transcript
from tests.helpers import spoken


def test_windows_overlap_and_keep_word_times():
    transcript = spoken(" ".join(f"w{i}" for i in range(100)))  # starts at 0..99 s
    chunks = chunk_transcript("v", transcript, 45, 15)
    assert [(c.start, c.end) for c in chunks] == [(0, 44.5), (30, 74.5), (60, 99.5)]
    assert set(chunks[0].text.split()) & set(chunks[1].text.split()) == {
        f"w{i}" for i in range(30, 45)
    }


def test_every_word_is_in_a_chunk():
    transcript = spoken(" ".join(f"w{i}" for i in range(313)), start=7.3, step=0.37)
    chunks = chunk_transcript("v", transcript, 45, 15)
    assert {w for c in chunks for w in c.text.split()} == {w.word for w in transcript.words}


def test_no_final_chunk_that_only_repeats_the_overlap():
    # 45 words end inside the first window, so a window at 30 s adds nothing.
    assert len(chunk_transcript("v", spoken("w " * 45), 45, 15)) == 1
    assert len(chunk_transcript("v", spoken("w " * 46), 45, 15)) == 2


def test_silence_makes_no_chunk_and_ids_stay_unique():
    first, second = spoken("hello there"), spoken("back again", start=500)
    transcript = Transcript(text="", words=first.words + second.words)
    chunks = chunk_transcript("v", transcript, 45, 15)
    assert chunks[0].text == "hello there"
    assert chunks[-1].text == "back again"
    assert all(c.text for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)


def test_empty_transcript():
    assert chunk_transcript("v", Transcript(text="", words=[]), 45, 15) == []


@pytest.mark.parametrize("size,overlap", [(0, 0), (45, 45), (45, -1)])
def test_invalid_sizes(size, overlap):
    with pytest.raises(ValueError):
        chunk_transcript("v", spoken("a b"), size, overlap)
