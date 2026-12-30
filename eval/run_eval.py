"""Compare full-transcript search (A) with vector search plus Claude (B).

    python -m eval.run_eval                  # retrieval recall only, free
    python -m eval.run_eval --estimate       # count tokens for A and B, free
    python -m eval.run_eval --claude         # full comparison, costs Claude money
    python -m eval.run_eval --report FILE    # print the table of a saved run

Questions with an empty "answers" list have no answer in the library. They
measure false alarms and are left out of every accuracy figure.
"""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import combinations
from pathlib import Path
from statistics import mean, median
from types import SimpleNamespace

from app.config import settings
from app.services.search import SearchService
from eval.library import QUESTIONS, RESULTS_DIR, build_index, load_transcripts
from eval.metrics import (
    best_iou, matches, mcnemar_p, precision, recall_at_k, wilson,
)

KS = (1, 5, 10, 20)
CONTEXT_SECONDS = 45  # used by approach C, one chunk length on each side
TITLES = {"A": "A: full transcripts", "B": "B: vector search", "C": "C: B plus context"}


def spans(items) -> list:
    return [(i["video_id"], i["start"], i["end"]) for i in items]


def load_questions(video_ids) -> list:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    ids = [q["id"] for q in questions]
    if len(set(ids)) != len(ids):
        raise SystemExit("questions.json has duplicate ids")
    for q in questions:
        for a in q["answers"]:
            if a["video_id"] not in video_ids or not 0 <= a["start"] < a["end"]:
                raise SystemExit(f"{q['id']}: bad answer {a}")
    return questions


def run_question(q, service, transcripts, index, approaches="AB") -> dict:
    """Run the approaches on one question, in reverse order on every second question."""
    def timed(call):
        started = time.perf_counter()
        try:
            result = call()
        except Exception as error:  # a failure counts as a wrong answer
            return {"error": repr(error), "seconds": time.perf_counter() - started,
                    "segments": [], "input_tokens": 0, "output_tokens": 0}
        return {
            "seconds": time.perf_counter() - started,
            "segments": [
                {"video_id": s.video_id, "start": s.start_time, "end": s.end_time,
                 "score": s.relevance_score, "text": s.text}
                for s in result.segments
            ],
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
        }

    calls = {
        "A": lambda: service.search_full(transcripts, q["question"]),
        "B": lambda: service.search_vector(
            transcripts, index, q["question"], settings.RETRIEVAL_K),
        "C": lambda: service.search_vector(
            transcripts, index, q["question"], settings.RETRIEVAL_K,
            context_seconds=CONTEXT_SECONDS),
    }
    order = approaches if q["position"] % 2 == 0 else approaches[::-1]
    return {name: timed(calls[name]) for name in order}


def retrieval_report(records) -> None:
    answerable = [r for r in records if r["answers"]]
    print(f"\nRetrieval only, n={len(answerable)} answerable questions")
    print("| k | recall@k | questions with a hit | 95% CI |\n|---|---|---|---|")
    for k in KS:
        recalls = [recall_at_k(spans(r["retrieved"]), spans(r["answers"]), k) for r in answerable]
        hits = sum(x > 0 for x in recalls)
        low, high = wilson(hits, len(recalls))
        print(f"| {k} | {mean(recalls):.2f} | {hits}/{len(recalls)} | {low:.2f}-{high:.2f} |")


def claude_report(records) -> None:
    answerable = [r for r in records if r["answers"]]
    unanswerable = [r for r in records if not r["answers"]]
    names = [n for n in "ABC" if n in records[0]]
    columns, first_correct = {}, {}
    for name in names:
        found = [spans(r[name]["segments"]) for r in answerable]
        gold = [spans(r["answers"]) for r in answerable]
        first = [bool(f) and any(matches(f[0], g) for g in gs) for f, gs in zip(found, gold)]
        first_correct[name] = first
        low, high = wilson(sum(first), len(first))
        everything = [r[name] for r in records]
        ok = [e for e in everything if "error" not in e] or everything
        columns[name] = [
            f"{sum(first)}/{len(first)} ({low:.2f}-{high:.2f})",
            f"{mean(recall_at_k(f, g, len(f)) for f, g in zip(found, gold)):.2f}",
            f"{mean(precision(f, g) for f, g in zip(found, gold)):.2f}",
            f"{mean(best_iou(f, g) for f, g in zip(found, gold)):.2f}",
            f"{sum(bool(r[name]['segments']) for r in unanswerable)}/{len(unanswerable)}",
            f"{median(e['seconds'] for e in ok):.1f} s",
            f"{max(e['seconds'] for e in ok):.1f} s",
            f"{mean(e['input_tokens'] for e in ok):,.0f}",
            f"{mean(e['output_tokens'] for e in ok):,.0f}",
            str(sum("error" in e for e in everything)),
        ]
    labels = [
        "First result correct (95% CI)", "Recall over all results", "Precision",
        "IoU of first result", "False alarms on unanswerable questions",
        "Median latency", "Slowest", "Mean input tokens", "Mean output tokens", "Errors",
    ]
    print(f"\nEnd to end, n={len(answerable)} answerable + {len(unanswerable)} unanswerable")
    print(f"| | {' | '.join(TITLES[n] for n in names)} |")
    print("|---" * (len(names) + 1) + "|")
    for row, label in enumerate(labels):
        print(f"| {label} | {' | '.join(columns[n][row] for n in names)} |")
    print()
    for x, y in combinations(names, 2):
        only_x, only_y, p = mcnemar_p(first_correct[x], first_correct[y])
        print(f"First result: only {x} correct {only_x}, only {y} correct {only_y}, "
              f"exact McNemar p={p:.2f}")


def estimate(questions, transcripts, index) -> None:
    """Count input tokens of the real requests with the free counting endpoint."""
    from anthropic import Anthropic

    client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    counts = []

    def count_only(*, model, messages, **_):
        counts.append(client.messages.count_tokens(model=model, messages=messages).input_tokens)
        return SimpleNamespace(
            stop_reason="end_turn", parsed_output=SimpleNamespace(segments=[]),
            usage=SimpleNamespace(input_tokens=0, output_tokens=0))

    service = SearchService(SimpleNamespace(messages=SimpleNamespace(parse=count_only)))
    service.search_full(transcripts, questions[0]["question"])
    full = counts.pop()
    for q in questions[:5]:
        service.search_vector(transcripts, index, q["question"], settings.RETRIEVAL_K)
    b_counts, counts = counts, []
    for q in questions[:5]:
        service.search_vector(transcripts, index, q["question"], settings.RETRIEVAL_K,
                              context_seconds=CONTEXT_SECONDS)
    c_counts, counts = counts, b_counts
    print(f"C about {mean(c_counts):,.0f} input tokens per question")
    print(f"Input tokens per question: A {full:,}, B about {mean(counts):,.0f} "
          f"(mean of {len(counts)}); total for {len(questions)} questions about "
          f"{len(questions) * (full + mean(counts)):,.0f}, plus output")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude", action="store_true")
    parser.add_argument("--approaches", default="AB", choices=["AB", "ABC", "C"])
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--workers", type=int, default=4, help="questions run at the same time")
    args = parser.parse_args()

    if args.report:
        saved = json.loads(args.report.read_text(encoding="utf-8"))
        retrieval_report(saved["records"])
        if any(n in saved["records"][0] for n in TITLES):
            claude_report(saved["records"])
        return

    transcripts = load_transcripts()
    questions = load_questions(transcripts)
    index = build_index(transcripts)
    print(f"{len(transcripts)} videos, {index.count()} chunks, {len(questions)} questions")
    if args.estimate:
        return estimate(questions, transcripts, index)

    records = []
    for position, q in enumerate(questions):
        chunks = index.search(q["question"], max(KS))
        records.append({**q, "position": position, "retrieved": [
            {"video_id": c.video_id, "start": c.start, "end": c.end,
             "similarity": c.similarity} for c in chunks]})
    if args.claude:
        service = SearchService()
        with ThreadPoolExecutor(args.workers) as pool:
            answers = pool.map(lambda r: run_question(
                r, service, transcripts, index, args.approaches), records)
            for record, answer in zip(records, answers):
                record.update(answer)

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    out.write_text(json.dumps({
        "model": settings.CLAUDE_MODEL, "effort": settings.CLAUDE_EFFORT,
        "embedding_model": settings.EMBEDDING_MODEL,
        "chunk_seconds": settings.CHUNK_SECONDS,
        "overlap_seconds": settings.CHUNK_OVERLAP_SECONDS,
        "k": settings.RETRIEVAL_K, "context_seconds_c": CONTEXT_SECONDS, "workers": args.workers,
        "videos": len(transcripts), "chunks": index.count(), "records": records,
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    retrieval_report(records)
    if args.claude:
        claude_report(records)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
