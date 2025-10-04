# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Video RAG System - A video content search system that allows users to upload videos, automatically transcribe audio to text using Deepgram, and perform natural language queries to find specific segments within the video.

## Core Architecture

This project implements a RAG (Retrieval-Augmented Generation) system with two main implementation approaches:

### Approach A: Simple Version (Direct LLM Matching)
- Best for videos < 30 minutes
- Sends full transcript to Claude API for segment matching
- Simpler implementation (~200 lines)
- Query response: 3-8 seconds
- No additional services required

### Approach B: Advanced Version (Vector Search + LLM)
- Best for videos > 30 minutes or production systems
- Uses vector embeddings and similarity search
- More complex implementation (~800-1000 lines)
- Query response: 1-2 seconds
- Requires embedding API and vector database

## System Components

### 1. Video Processing Module
- Extract audio from video files using FFmpeg
- Convert to Deepgram-compatible formats (WAV/MP3/FLAC)
- Store video and audio files (local or S3)

### 2. Transcription Module (Deepgram)
- Generate word-level timestamped transcripts
- Deepgram model: `nova-2`
- Critical features: word-level timestamps, punctuation, utterances
- Transcript format includes confidence scores and speaker diarization

### 3. RAG Search Module
**Approach A**: Direct Claude API calls with full transcript
**Approach B**:
- Chunk transcripts into 60-second segments
- Generate embeddings (OpenAI text-embedding-3-small or similar)
- Store in vector database (Pinecone/Weaviate/Qdrant/FAISS)
- Perform vector search then refine with Claude

### 4. LLM Integration (Claude API)
- Model: `claude-sonnet-4-20250514`
- Structured prompts requesting JSON output
- Returns segments with: text, start_time, end_time, relevance_score, reason

### 5. Frontend Display
- React-based video player with timeline markers
- Display search results with clickable timestamps
- Jump-to-segment functionality

## Technology Stack

### Recommended Stack
- **Frontend**: React 18+ with TypeScript, Tailwind CSS
- **Video Player**: react-player or video.js
- **Backend**: Express.js / Fastify / Serverless (Vercel/AWS Lambda)
- **Transcription**: Deepgram API
- **LLM**: Anthropic Claude API
- **Embedding** (Approach B): OpenAI / Voyage AI / Cohere
- **Vector DB** (Approach B): Pinecone / Weaviate / Qdrant / FAISS
- **Storage**: AWS S3 / Cloudflare R2 / Local filesystem
- **Database**: PostgreSQL / MongoDB / SQLite
- **Audio Processing**: FFmpeg (fluent-ffmpeg wrapper)

## API Endpoints

### POST /api/upload
Upload video file (multipart/form-data)
Returns: video_id, filename, duration, size, status

### POST /api/transcribe
Trigger transcription for uploaded video
Request: { video_id, language? }
Returns: transcript_id, status, progress, transcript

### POST /api/query
Search for segments in video
Request: { video_id, query, max_results? }
Returns: segments array with text, timestamps, relevance scores

## Development Strategy

### Start with Approach A (MVP)
1. Faster validation and prototyping
2. Lower initial complexity
3. Can migrate to Approach B later if needed

### Chunking Strategy (Approach B)
- Default chunk size: 60 seconds
- Maintain word-level timestamp precision
- Include context (before/after segments) for better matching

### Prompt Engineering Guidelines
- Use clear, structured prompts with XML tags
- Request JSON output format explicitly
- Include relevance_score threshold (> 0.7)
- Sort results by relevance descending
- Provide reasoning for each match

## Data Structures

### Transcript Format
```json
{
  "video_id": "vid_abc123",
  "duration": 3600.5,
  "language": "en",
  "transcript": {
    "text": "full transcript text...",
    "words": [
      {
        "word": "example",
        "start": 0.5,
        "end": 1.2,
        "confidence": 0.98
      }
    ],
    "utterances": [
      {
        "speaker": 0,
        "start": 0.5,
        "end": 10.2,
        "text": "utterance text"
      }
    ]
  }
}
```

### Search Response Format
```json
{
  "video_id": "vid_abc123",
  "query": "user query",
  "segments": [
    {
      "text": "matched text",
      "start_time": 0.5,
      "end_time": 10.2,
      "relevance_score": 0.95,
      "reason": "explanation",
      "speaker": 0
    }
  ]
}
```

## Security & Validation

- Store API keys in environment variables (DEEPGRAM_API_KEY, ANTHROPIC_API_KEY)
- Validate video file types (MP4, MOV, AVI, etc.)
- Limit file size (recommended: 500MB max)
- Implement rate limiting for API endpoints
- Configure CORS properly for frontend access
- Validate JSON responses from LLM before parsing

## Performance Considerations

- Cache transcripts to avoid re-transcription
- Implement request queuing for concurrent uploads
- Use streaming for long video processing
- For Approach B: optimize chunk size and Top-K parameter
- Monitor API costs (Deepgram + Claude + optional embedding)

## Cost Estimates (1-hour video, 100 queries)

**Approach A**: ~$1.50 (12K tokens per query to Claude)
**Approach B**: ~$0.30 (preprocessing + small Claude queries)

## Error Handling

- Handle Deepgram API failures gracefully
- Manage Claude API rate limits (retry with backoff)
- Validate JSON responses and provide fallbacks
- Handle malformed video files
- Provide user-friendly error messages

## Testing Recommendations

- Unit tests for chunking, timestamp alignment, JSON parsing
- Integration tests for full upload-to-search pipeline
- Test with various video lengths and formats
- Validate search accuracy with known query/segment pairs
- Load testing for concurrent uploads

## Future Enhancement Ideas

- Multi-language support
- Speaker identification and diarization
- Automatic chapter generation
- Video summarization
- Clip export functionality
- Integration with YouTube/Vimeo
- Real-time transcription for live video
