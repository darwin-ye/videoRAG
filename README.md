# Video RAG

Search inside videos with natural language. Deepgram transcribes the audio. Claude returns the matching time ranges.

There are two ways to search:

- **One video, full transcript (Approach A).** Claude reads the whole transcript. The web page uses this.
- **Many videos, vector search (Approach B).** A local embedding model and Chroma find 20 candidate chunks, and Claude picks the relevant time ranges from them. This is available through the API only.

## Demo

![Upload and Transcribe](demonstration/1.png)
*Upload your video and transcribe it with Deepgram*

![Search with Natural Language](demonstration/2.png)
*Search using natural language questions, not just keywords*

![Jump to Timestamp](demonstration/3.png)
*Click on results to jump directly to that moment in the video*

## Prerequisites

- Python 3.12
- Conda (Anaconda or Miniconda)
- FFmpeg
- Deepgram API key
- Anthropic API key

## Quick Start

### 1. Clone the Repository

```bash
git clone git@github.com:darwin-ye/videoRAG.git
cd videoRAG
```

### 2. Run Setup Script

```bash
./setup.sh
```

This will:
- Create a conda environment called `videoRAG_env`
- Install all Python dependencies
- Create necessary directories
- Generate a `.env` template file

### 3. Configure API Keys

Edit the `.env` file and add your API keys:

```bash
DEEPGRAM_API_KEY=your_deepgram_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

Get your API keys:
- Deepgram: https://console.deepgram.com/
- Anthropic: https://console.anthropic.com/

### 4. Activate Environment and Run

```bash
conda activate videoRAG_env
python main.py
```

The application will be available at `http://localhost:8000`

### 5. Use the Web Interface

Open your browser and navigate to `http://localhost:8000`

The web interface provides a simple 3-step workflow:
1. **Upload Video**: Drag and drop or browse for your video file
2. **Transcribe**: Click to transcribe the video (uses Deepgram API)
3. **Search**: Enter natural language queries to find relevant segments

Click on any search result to jump directly to that timestamp in the video!

## API Usage (Optional - use Web Interface instead)

### 1. Upload Video

```bash
curl -X POST "http://localhost:8000/api/upload" \
  -F "video=@your_video.mp4"
```

Response:
```json
{
  "video_id": "abc123...",
  "filename": "your_video.mp4",
  "duration": 120.5,
  "size": 15728640,
  "status": "uploaded"
}
```

### 2. Transcribe Video

```bash
curl -X POST "http://localhost:8000/api/transcribe" \
  -H "Content-Type: application/json" \
  -d '{"video_id": "abc123..."}'
```

Response:
```json
{
  "video_id": "abc123...",
  "transcript_id": "abc123...",
  "status": "completed",
  "transcript": {
    "text": "Full transcript text...",
    "words": [
      {
        "word": "Hello",
        "start": 0.5,
        "end": 1.2,
        "confidence": 0.98
      }
    ]
  }
}
```

### 3. Query Segments

```bash
curl -X POST "http://localhost:8000/api/query" \
  -H "Content-Type: application/json" \
  -d '{
    "video_id": "abc123...",
    "query": "find segments about travel",
    "max_results": 5
  }'
```

Response:
```json
{
  "video_id": "abc123...",
  "query": "find segments about travel",
  "segments": [
    {
      "text": "Today we went to Beijing for travel",
      "start_time": 45.2,
      "end_time": 52.8,
      "relevance_score": 0.95,
      "reason": "Explicitly mentions travel"
    }
  ],
  "total_matches": 1
}
```

### 4. Search All Videos

Transcribing a video also adds it to the vector index. `POST /api/index` indexes every saved transcript again.

```bash
curl -X POST "http://localhost:8000/api/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "why are documents split into chunks?", "max_results": 5}'
```

The response has the same fields as above, and each segment also has a `video_id`.

API docs run at http://localhost:8000/docs.

## How It Works

1. **Chunking** (`app/services/chunking.py`): 45-second windows with 15 seconds of overlap. Each chunk keeps the start time of its first word and the end time of its last word.
2. **Embedding** (`embeddings.py`): `BAAI/bge-small-en-v1.5` runs locally and gives 384 dimensions. Queries get the prefix that the model expects.
3. **Index** (`vector_index.py`): a persistent Chroma collection with cosine distance. Each model and chunk setting has its own collection.
4. **Retrieval and selection** (`search.py`): the 20 nearest chunks are merged where they overlap and mapped back to the original transcript lines. Claude reads those lines and returns structured time ranges.

Both approaches use the same Claude model, prompt, line format and output schema. They differ only in how much of the transcript Claude sees.

## Evaluation

The library has 7 Creative Commons talks on RAG, vector databases and machine learning (174 minutes, 347 chunks). They are listed in `eval/sources.json`. Four of them cover nearly the same topic, which makes it harder to find the right passage.

### Retrieval

32 questions with an answer in the library, measured 2026-12-30 with the revised labels:

| k | recall@k | questions with at least one hit | 95% CI |
|---|---|---|---|
| 1 | 0.51 | 18/32 | 0.39-0.72 |
| 5 | 0.83 | 28/32 | 0.72-0.95 |
| 10 | 0.88 | 29/32 | 0.76-0.97 |
| 20 | 0.95 | 31/32 | 0.84-0.99 |

Recall@k is the share of correct passages found in the first k chunks. The interval is a Wilson interval for the hit rate. A chunk counts as a match when it comes from the same video and the overlap covers at least half of the shorter span. Random chunks would reach a recall@20 of about 0.09.

### Full transcripts (A) against vector search (B)

37 questions (32 answerable, 5 without an answer), run once per model on 2026-12-30. Both approaches use the same model, prompt and output format. There were no failed requests.

| | Sonnet 5.6, A | Sonnet 5.6, B | Haiku 5.5, A | Haiku 5.5, B |
|---|---|---|---|---|
| First result correct | 32/32 | 32/32 | 27/32 | 29/32 |
| Recall over all results | 1.00 | 0.97 | 0.90 | 0.91 |
| Precision | 0.83 | 0.88 | 0.64 | 0.71 |
| IoU of first result | 0.72 | 0.74 | 0.45 | 0.48 |
| False alarms on unanswerable questions | 0/5 | 0/5 | 0/5 | 0/5 |
| Median latency | 3.5 s | 2.8 s | 3.3 s | 3.5 s |
| Mean input tokens | 77,282 | 6,907 | 77,235 | 6,860 |
| Cost per question, no caching | $0.159 | $0.017 | $0.0081 | $0.0011 |

- No accuracy difference was found. With Haiku 5.5, only A was correct on 2 questions and only B on 4 (exact McNemar p=0.69). With Sonnet 5.6 both were correct on every question, so these questions are too easy to separate A and B on that model.
- B sent about 91% fewer input tokens.
- A could use prompt caching, which was not tested. From list prices, a cached Sonnet 5.6 call for A would cost about $0.012, less than B, not counting cache writes. At this library size, the cost advantage of B depends on how often the library is queried.

### Broad questions from the author

The author wrote four broad questions, such as "What is RAG?" and "What role does a vector database play in RAG?" (`eval/questions_author.json`), and judged the first result of each approach without seeing where it came from (`eval/author_judgements.json`). This was done after the results above were known.

| First result | Sonnet 5.6, A | Sonnet 5.6, B | Haiku 5.5, A | Haiku 5.5, B |
|---|---|---|---|---|
| Answers the question | 4/4 | 1/4 | 3/4 | 1/4 |
| Answers part of it | 0/4 | 2/4 | 1/4 | 2/4 |
| Does not answer it | 0/4 | 1/4 | 0/4 | 1/4 |

Four questions are too few for a general claim, but B did worse here on both models. One likely cause is that a broad question needs a long explanation, and vector search returned only parts of it. For three of the four questions, B could read only 17% to 63% of the passage that Sonnet 5.6 returned first for A.

Approach C is an attempt to fix this. It also sends the 45 seconds before and after each retrieved chunk (`CONTEXT_SECONDS`, off by default). On the 37 questions with Haiku 5.5, the first result was correct for 30/32, with 12,475 mean input tokens. That shows no clear loss on narrow questions. **C has not been tested on broad questions**, so it is not known whether it solves the problem.

### How the labels were made

Claude wrote 37 questions and marked the correct passages from the transcripts. Five questions have no answer in the library on purpose. Codex then labelled the same questions without seeing those answers. The two label sets agreed on 31 of 37 questions. The other six were settled before the first retrieval run, on 2026-12-29. That run gave recall@1/5/10/20 of 0.48/0.80/0.85/0.92.

After that run, a further review changed five questions: three were reworded (q01, q22, q31) and two had a correct passage extended (q15, q23). Recall is now 0.51/0.83/0.88/0.95. The new questions with a hit all come from one reworded question (q01), which went from no match in the first 20 chunks to a match in first place. The revised labels were therefore not fixed before the first results. The project author then checked eight questions: every disputed one and every one changed in the review. For seven, the author read the marked passages in the transcript, accepted five and corrected two (q23, q32). For q29, the author decided to keep a passage that the AI review had removed. The other 29 questions were labelled by AI only.

### Limits

- 32 questions is a small sample, so the intervals are wide.
- The questions were written by a model that had read the transcripts, so their wording may be closer to the source than real user queries.
- The settings (chunk length, overlap, model, k) were chosen before the evaluation and were not tuned.
- The score depends on the wording of the questions and on the labels. In the first run, leaving out one question that was reworded, recall@20 is 0.97 with the original Claude labels and 0.95 with the Codex labels.

### Run it

```bash
python -m eval.ingest            # list the files in eval/media, free
python -m eval.ingest --yes      # transcribe them, uses Deepgram credit
python -m eval.run_eval          # retrieval recall, free
python -m eval.run_eval --claude # full comparison of A and B, uses Claude credit
python -m eval.run_eval --claude --approaches ABC  # also run approach C
```

Audio and transcripts are not in the repository. Save each video from `eval/sources.json` in `eval/media` with its `id` as the file name. A new transcription may differ slightly from the one used here.

## Development

### Running in Development Mode

```bash
conda activate videoRAG_env
uvicorn main:app --reload
```

### Testing

```bash
pytest
```

The tests use a fake Claude client and a fake embedder, so they need no API keys and cost nothing.

## Troubleshooting

### FFmpeg not found
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt-get install ffmpeg
```

### API Key errors
Make sure your `.env` file has valid API keys and no extra spaces.

### Port already in use
Change the PORT in `.env` file or kill the process using port 8000.

## License

MIT

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
