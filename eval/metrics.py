"""Scoring rules for the evaluation. Pure functions, no API calls."""

from math import comb, sqrt
from typing import List, Sequence, Tuple

Span = Tuple[str, float, float]  # video_id, start, end


def overlap(a: Span, b: Span) -> float:
    """Shared seconds of two spans. Zero when the videos differ."""
    return max(0.0, min(a[2], b[2]) - max(a[1], b[1])) if a[0] == b[0] else 0.0


def matches(found: Span, gold: Span) -> bool:
    """True when the overlap covers at least half of the shorter span.

    Using the shorter span lets a 45-second chunk match a 10-second answer, and
    also match a part of a 3-minute answer.
    """
    shorter = min(found[2] - found[1], gold[2] - gold[1])
    return shorter > 0 and overlap(found, gold) >= 0.5 * shorter


def iou(a: Span, b: Span) -> float:
    """Shared time divided by total time covered. Punishes spans that are too long."""
    shared = overlap(a, b)
    union = (a[2] - a[1]) + (b[2] - b[1]) - shared
    return shared / union if union > 0 else 0.0


def recall_at_k(found: Sequence[Span], gold: Sequence[Span], k: int) -> float:
    """Share of the correct spans matched by the first k results."""
    return sum(any(matches(f, g) for f in found[:k]) for g in gold) / len(gold)


def best_iou(found: Sequence[Span], gold: Sequence[Span]) -> float:
    """IoU of the first result with its closest correct span."""
    return max((iou(found[0], g) for g in gold), default=0.0) if found else 0.0


def precision(found: Sequence[Span], gold: Sequence[Span]) -> float:
    """Share of the returned results that match a correct span."""
    return sum(any(matches(f, g) for g in gold) for f in found) / len(found) if found else 0.0


def wilson(successes: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    """95% confidence interval for a proportion. Suits small samples."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_p(a_correct: List[bool], b_correct: List[bool]) -> Tuple[int, int, float]:
    """Exact McNemar test on paired results: (only A right, only B right, p-value)."""
    only_a = sum(a and not b for a, b in zip(a_correct, b_correct))
    only_b = sum(b and not a for a, b in zip(a_correct, b_correct))
    n = only_a + only_b
    if n == 0:
        return (0, 0, 1.0)
    tail = sum(comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2**n
    return (only_a, only_b, min(1.0, 2 * tail))
