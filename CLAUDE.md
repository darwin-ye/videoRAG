# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A FastAPI app that finds the moments in videos that answer a question. Deepgram transcribes the audio with timestamps. Two search approaches exist side by side:

- **A, full transcript**: Claude reads the whole transcript. Baseline. Used by `POST /api/query` (one video) and by the web page.
- **B, vector search**: a local embedding model and Chroma find the 20 closest chunks across all videos, then Claude picks the relevant segments. Used by `POST /api/search`. API only, the web page does not use it.
- **C** is B plus the transcript just before and after each chunk (`CONTEXT_SECONDS`, 0 by default). Its effect on broad questions is untested.

## Reading order

Follow one search from start to end:

1. `app/models.py`: `Transcript`, with words and utterances that carry times in seconds.
2. `app/services/chunking.py`: 45 s windows that overlap by 15 s, so a new window starts every 30 s.
3. `app/services/embeddings.py`: text to vector with `BAAI/bge-small-en-v1.5`. Queries get a prefix, passages do not.
4. `app/services/vector_index.py`: stores vectors in a persistent Chroma collection and returns the k closest chunks by cosine similarity.
5. `app/services/search.py`: `search_vector` (B) and `search_full` (A). Both end in `_ask_claude`, so they share the prompt, model and output schema.
6. `app/routes/video.py`: the endpoints. `/api/transcribe` also indexes the video, `/api/index` rebuilds the index, `/api/search` runs B.
7. `eval/metrics.py`, then `eval/run_eval.py`: scoring rules, then the comparison of A, B and C.

`tests/` shows each part in isolation with a fake Claude client and a fake embedder.

## Commands

Run from the repository root. These commands use a local `.venv` (not in git). With the conda environment from `setup.sh`, drop the `.venv/bin/` prefix.

```bash
.venv/bin/python -m pytest -q                      # free, no keys needed
.venv/bin/uvicorn main:app --reload                # web app on port 8000
.venv/bin/python -m eval.run_eval                  # retrieval recall, free
.venv/bin/python -m eval.run_eval --report FILE    # print the tables of a saved run, free
.venv/bin/python -m eval.run_eval --estimate       # count tokens, free, needs a key
.venv/bin/python -m eval.run_eval --claude         # COSTS MONEY: about $6.50 on Sonnet 5.6
.venv/bin/python -m eval.ingest --yes              # COSTS MONEY: Deepgram
```

## Rules

- Ask before any command that costs money. Never print or commit the keys in `.env`.
- The repository is public. Ask before pushing.
- `eval/questions.json` is frozen. Do not change labels or tune settings to raise the scores. Report new results next to the old ones.
- README numbers must come from a saved run in `eval/results/` (not in git) and state the sample size. The README also records who made and checked the labels. Keep that accurate.
- Run only one process at a time that opens `eval/vector_index`. Each run rebuilds the index, and two at once make Chroma fail with "Error finding id". Threads inside one process are fine.

## Design choices and known limits

- Chroma collection names include the model and chunk settings, so vectors from different settings never mix.
- Overlapping chunks are merged and mapped back to transcript lines before Claude sees them. This avoids sending a line twice and gives finer timestamps than a chunk.
- On 32 narrow questions A and B showed no accuracy difference, and B sent about 91% fewer input tokens. On four broad questions B did clearly worse, probably because long explanations are cut. See Evaluation in the README.
- The embedding model is English only.
- `video_rag_architecture.md` is the original plan. It does not describe the current code.
