import pytest

from eval.metrics import best_iou, iou, matches, mcnemar_p, precision, recall_at_k, wilson

GOLD = ("v", 100, 120)


def test_match_needs_same_video_and_half_of_the_shorter_span():
    assert matches(("v", 90, 135), GOLD)          # chunk contains the answer
    assert matches(("v", 110, 155), GOLD)         # exactly half of the answer
    assert not matches(("v", 111, 156), GOLD)
    assert not matches(("other", 100, 120), GOLD)
    assert matches(("v", 0, 45), ("v", 0, 180))   # chunk inside a long answer


def test_iou_punishes_long_spans():
    assert iou(GOLD, GOLD) == 1
    assert iou(("v", 0, 200), GOLD) == pytest.approx(0.1)


def test_recall_at_k_counts_correct_spans():
    gold = [GOLD, ("w", 0, 10)]
    found = [("v", 0, 10), ("v", 100, 120), ("w", 0, 10)]
    assert [recall_at_k(found, gold, k) for k in (1, 2, 3)] == [0, 0.5, 1]


def test_empty_results():
    assert recall_at_k([], [GOLD], 5) == precision([], [GOLD]) == best_iou([], [GOLD]) == 0


def test_wilson_known_value():
    assert wilson(15, 30) == pytest.approx((0.3315, 0.6685), abs=1e-3)


def test_mcnemar():
    assert mcnemar_p([True] * 5 + [False], [False] * 5 + [False]) == (5, 0, 0.0625)
    assert mcnemar_p([True], [True]) == (0, 0, 1.0)
