# Video RAG System - Complete Architecture Document

> This is the original plan from 2025. The current code differs. See README.md for what is built and measured.

## Project Overview

A video content search system that allows users to upload videos, automatically transcribe audio to text using Deepgram, and perform natural language queries to find specific segments within the video. Similar to chatcut.io functionality.

### Core Features
- Video upload and processing
- Audio-to-text transcription with timestamps (Deepgram)
- RAG-based semantic search on transcript
- Intelligent segment matching with LLM
- Interactive UI for result visualization and video playback

---

## System Architecture Overview

```
┌─────────────┐
│  Frontend   │ (React)
│  - Upload   │
│  - Chat UI  │
│  - Player   │
└──────┬──────┘
       │
       ↓
┌─────────────────────────────────────┐
│       Backend API Layer              │
├─────────────────────────────────────┤
│  API Routes:                         │
│  - POST /upload                      │
│  - POST /transcribe                  │
│  - POST /query                       │
└──────┬──────────────────────────────┘
       │
       ↓
┌─────────────────────────────────────┐
│      Core Processing Modules         │
├─────────────────────────────────────┤
│  1. Video Processing                 │
│     - Audio extraction               │
│     - Format conversion              │
│                                      │
│  2. Transcription (Deepgram)         │
│     - API integration                │
│     - Timestamped transcript         │
│                                      │
│  3. RAG Search Module                │
│     - Embedding generation (optional)│
│     - Vector database (optional)     │
│     - LLM query processing (Claude)  │
│                                      │
│  4. Segment Matching                 │
│     - Timestamp alignment            │
│     - Result metadata generation     │
└─────────────────────────────────────┘
       │
       ↓
┌─────────────────────────────────────┐
│        Data Storage Layer            │
├─────────────────────────────────────┤
│  - Video files (S3/Local)            │
│  - Transcripts (Database/Files)      │
│  - Vector indices (Pinecone/Local)   │
└─────────────────────────────────────┘
```

---

## Detailed Module Design

### Module 1: Video Upload & Processing

**Input**: User-uploaded video file (MP4, MOV, etc.)

**Processing Pipeline**:
```
Video file → Save to storage → Extract audio track → Convert to Deepgram format
                                                      (WAV/MP3/FLAC)
```

**Output**:
- Video file path
- Audio file path
- Video metadata (duration, format, etc.)

**Technical Requirements**:
- FFmpeg for audio extraction
- File storage (local or cloud S3)
- Metadata database

---

### Module 2: Audio Transcription (Deepgram)

**Input**: Audio file

**Deepgram API Configuration**:
```json
{
  "model": "nova-2",
  "language": "en",  // or "zh" for Chinese
  "punctuate": true,
  "utterances": true,
  "timestamps": true  // Critical: word-level timestamps
}
```

**Expected Output Format**:
```json
{
  "transcript": "Today we went to Beijing for travel, saw the Great Wall...",
  "words": [
    {"word": "Today", "start": 0.5, "end": 1.2},
    {"word": "we", "start": 1.3, "end": 1.8},
    {"word": "went", "start": 1.9, "end": 2.3},
    {"word": "to", "start": 2.4, "end": 2.7},
    {"word": "Beijing", "start": 2.8, "end": 3.5},
    {"word": "travel", "start": 3.6, "end": 4.2}
  ]
}
```

**Key Features**:
- Word-level timestamp precision
- Speaker diarization (optional)
- Confidence scores
- Punctuation and formatting

---

### Module 3: RAG Search System

This is the core module with two implementation approaches:

#### **Approach A: Simple Version (Direct LLM Matching)**

**Best for**: Short videos (< 30 minutes)

**Architecture**:
```
User Query → Claude API (with full transcript) → Matched segments + timestamps
```

**Implementation**:
```javascript
async function searchSegments(transcript, userQuery) {
  const prompt = `
    Here is the video transcript with timestamps:
    ${transcript}
    
    User query: "${userQuery}"
    
    Find all relevant segments and return in JSON format:
    {
      "segments": [
        {
          "text": "relevant text",
          "start_time": 0.5,
          "end_time": 3.8,
          "relevance_score": 0.95,
          "reason": "mentions travel"
        }
      ]
    }
  `;
  
  const response = await callClaudeAPI(prompt);
  return JSON.parse(response);
}
```

**Pros**:
- ✅ Simple implementation (~200 lines of code)
- ✅ No additional services needed
- ✅ Low cost for initial queries
- ✅ Fast development (1-2 days)

**Cons**:
- ❌ Video length limit (~10-20 hours due to context window)
- ❌ Slower query response (3-8 seconds)
- ❌ Higher cost for long videos with many queries

---

#### **Approach B: Advanced Version (Vector Search + LLM)**

**Best for**: Long videos (> 30 minutes) or production systems

**Architecture**:
```
Phase 1 (Preprocessing - once):
  Transcript → Chunk into segments → Generate embeddings → Store in vector DB

Phase 2 (Query - per request):
  User Query → Generate query embedding → Vector search (Top-K) 
  → Pass to Claude for refinement → Return final results
```

**Data Structure**:
```json
{
  "chunk_id": "chunk_001",
  "text": "Today we went to Beijing for travel, the weather was great",
  "start_time": 45.2,
  "end_time": 52.8,
  "embedding": [0.123, -0.456, 0.789, ...],  // 1536-dim vector
  "metadata": {
    "speaker": "narrator",
    "confidence": 0.95,
    "video_id": "vid_123"
  }
}
```

**Implementation Steps**:

1. **Chunking Strategy**:
```javascript
function chunkTranscript(transcript, chunkSizeSeconds = 60) {
  const chunks = [];
  let currentChunk = {
    text: "",
    start_time: 0,
    end_time: 0,
    words: []
  };
  
  for (const word of transcript.words) {
    if (word.end - currentChunk.start_time > chunkSizeSeconds) {
      chunks.push(currentChunk);
      currentChunk = { text: "", start_time: word.start, words: [] };
    }
    currentChunk.text += word.word + " ";
    currentChunk.end_time = word.end;
    currentChunk.words.push(word);
  }
  
  chunks.push(currentChunk);
  return chunks;
}
```

2. **Embedding Generation**:
```javascript
async function generateEmbeddings(chunks) {
  const embeddings = [];
  
  for (const chunk of chunks) {
    // Use OpenAI, Voyage AI, or similar
    const embedding = await embeddingAPI.create({
      input: chunk.text,
      model: "text-embedding-3-small"
    });
    
    embeddings.push({
      ...chunk,
      embedding: embedding.data[0].embedding
    });
  }
  
  return embeddings;
}
```

3. **Vector Database Storage**:
```javascript
// Example with Pinecone
async function indexChunks(chunks) {
  const index = pinecone.Index("video-transcripts");
  
  await index.upsert({
    vectors: chunks.map(chunk => ({
      id: chunk.chunk_id,
      values: chunk.embedding,
      metadata: {
        text: chunk.text,
        start_time: chunk.start_time,
        end_time: chunk.end_time,
        video_id: chunk.video_id
      }
    }))
  });
}
```

4. **Query Pipeline**:
```javascript
async function searchWithRAG(userQuery, videoId) {
  // 1. Generate query embedding
  const queryEmbedding = await generateEmbedding(userQuery);
  
  // 2. Vector search
  const searchResults = await vectorDB.search({
    vector: queryEmbedding,
    topK: 10,
    filter: { video_id: videoId }
  });
  
  // 3. Refine with Claude
  const topChunks = searchResults.matches.map(m => m.metadata);
  const prompt = `
    Here are the most relevant segments from the video:
    
    ${topChunks.map((c, i) => 
      `[${c.start_time}s - ${c.end_time}s] ${c.text}`
    ).join('\n')}
    
    User query: "${userQuery}"
    
    Select the most accurate matches and return JSON format.
  `;
  
  const refinedResults = await callClaudeAPI(prompt);
  return JSON.parse(refinedResults);
}
```

**Pros**:
- ✅ No video length limit
- ✅ Fast query response (1-2 seconds)
- ✅ Better search quality (semantic understanding)
- ✅ Lower cost for repeated queries

**Cons**:
- ❌ Complex implementation (~800-1000 lines)
- ❌ Requires additional services (embedding API, vector DB)
- ❌ Higher initial setup cost
- ❌ Requires tuning (chunk size, embedding model, etc.)

---

### Module 4: LLM Integration (Claude API)

**Prompt Engineering for Segment Matching**:

```
System: You are a video segment retrieval assistant.

Context: Below is the video transcript with timestamps.

<transcript>
[0.5s - 3.8s] Today we went to Beijing for travel
[4.0s - 7.2s] The Great Wall was truly magnificent
[8.1s - 12.5s] In the afternoon we had Peking duck
...
</transcript>

User Query: "{user_query}"

Task: Find all relevant segments that match the user's query.

Output Format (JSON only):
{
  "segments": [
    {
      "text": "relevant text snippet",
      "start_time": 0.5,
      "end_time": 3.8,
      "relevance_score": 0.95,
      "reason": "explicitly mentions travel"
    }
  ],
  "summary": "Found X segments mentioning travel activities"
}

Important:
- Only include segments with relevance_score > 0.7
- Provide clear reasoning for each match
- Sort by relevance_score descending
```

**API Call Example**:
```javascript
async function callClaudeAPI(prompt) {
  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": process.env.ANTHROPIC_API_KEY
    },
    body: JSON.stringify({
      model: "claude-sonnet-4-20250514",
      max_tokens: 4000,
      messages: [
        {
          role: "user",
          content: prompt
        }
      ]
    })
  });
  
  const data = await response.json();
  return data.content[0].text;
}
```

---

### Module 5: Result Display & Video Playback

**Frontend UI Structure**:

```
┌────────────────────────────────────────┐
│       Video Player Container           │
│   ┌──────────────────────────────┐     │
│   │   [Video Display Area]       │     │
│   │   ▶️ [===Progress====] 10:45  │     │
│   └──────────────────────────────┘     │
│   Timeline markers: 🔍 🔍    🔍        │
└────────────────────────────────────────┘

┌────────────────────────────────────────┐
│       Search Results Panel             │
├────────────────────────────────────────┤
│ 📍 Segment 1 (0:45 - 0:52)             │
│ "Today we went to Beijing for travel"  │
│ Relevance: 95% | Reason: Direct match  │
│ [▶️ Play] [⏭️ Jump to]                  │
├────────────────────────────────────────┤
│ 📍 Segment 2 (2:15 - 2:30)             │
│ "Planning next trip to Japan"          │
│ Relevance: 87% | Reason: Related topic │
│ [▶️ Play] [⏭️ Jump to]                  │
└────────────────────────────────────────┘
```

**Key Features**:
- Click segment to jump to timestamp
- Visual timeline markers showing match locations
- Highlight current playing segment
- Auto-play next segment option
- Export search results

---

## Complete Data Flow

### End-to-End Process:

```
1. User uploads video.mp4
   ↓
2. Backend saves file, extracts audio → audio.mp3
   ↓
3. Call Deepgram API → Returns transcript.json
   {
     "words": [
       {"word": "travel", "start": 3.1, "end": 3.8},
       ...
     ]
   }
   ↓
4. Save transcript to database/file
   ↓
5. [Optional for Approach B] Generate embeddings and index
   ↓
6. User queries: "Find all segments about travel"
   ↓
7. Frontend sends → POST /api/query 
   {
     "video_id": "vid_123",
     "query": "segments about travel"
   }
   ↓
8. Backend processes:
   - Load transcript
   - [Approach A] Send full transcript to Claude
   - [Approach B] Vector search → Top-K → Claude refinement
   - Return matched segments + timestamps
   ↓
9. Frontend displays results with playback controls
```

---

## Technology Stack Recommendations

### **Frontend**
- **Framework**: React 18+ with TypeScript
- **Styling**: Tailwind CSS
- **Video Player**: react-player or video.js
- **State Management**: React Context + Hooks
- **HTTP Client**: fetch API or axios

### **Backend** (Choose one)

**Option 1: Serverless (Recommended for MVP)**
- **Platform**: Vercel Functions / Netlify Functions / AWS Lambda
- **Pros**: Quick setup, auto-scaling, low maintenance
- **Cons**: Cold starts, execution time limits

**Option 2: Node.js Server**
- **Framework**: Express.js / Fastify / NestJS
- **Pros**: More control, no execution limits
- **Cons**: Requires server management

### **Core Services**
- **Transcription**: Deepgram API
- **LLM**: Anthropic Claude API (claude-sonnet-4-20250514)
- **Embedding** (for Approach B): OpenAI / Voyage AI / Cohere
- **Vector DB** (for Approach B): 
  - Cloud: Pinecone (free tier available)
  - Self-hosted: Weaviate / Qdrant
  - Embedded: FAISS / ChromaDB

### **Storage**
- **Videos/Audio**: 
  - Cloud: AWS S3 / Cloudflare R2 / Google Cloud Storage
  - Local: File system (for development)
- **Transcripts**: PostgreSQL / MongoDB / JSON files
- **Metadata**: PostgreSQL / SQLite

### **Audio Processing**
- **FFmpeg**: Audio extraction and conversion
- **Node.js wrapper**: fluent-ffmpeg

---

## Implementation Comparison

### Approach A vs Approach B

| Dimension | Approach A (Simple) | Approach B (Advanced) |
|-----------|--------------------|-----------------------|
| **Development Time** | 1-2 days | 5-7 days |
| **Code Complexity** | ~200 lines | ~800-1000 lines |
| **Dependencies** | Claude API only | Claude + Embedding + Vector DB |
| **Video Length Limit** | ~10-20 hours | Unlimited |
| **Query Speed** | 3-8 seconds | 1-2 seconds |
| **Cost per 100 queries** (1hr video) | ~$1.50 | ~$0.30 |
| **Search Quality** | Good | Excellent |
| **Maintenance** | Low | Medium |

### Cost Analysis Example

**Scenario**: 1-hour video, 100 user queries

**Approach A**:
```
- Transcript: ~12,000 tokens
- Per query: 12K input + 1K output ≈ $0.015
- 100 queries: $1.50
```

**Approach B**:
```
Preprocessing (one-time):
- Generate embeddings: 12K tokens ≈ $0.0012
- Vector storage: Free (Pinecone free tier)

Per query:
- Vector search: Free
- Query embedding: 10 tokens ≈ $0.000001
- Claude (Top-10 chunks): ~2K tokens ≈ $0.003
- 100 queries: $0.30
```

---

## MVP Development Roadmap

### Phase 1: Basic Prototype (Week 1)
**Approach A Implementation**

- [ ] Frontend: React app with video upload UI
- [ ] Video player integration (react-player)
- [ ] Mock transcript data (JSON file)
- [ ] Claude API integration for search
- [ ] Display search results
- [ ] Basic timestamp jumping

**Deliverable**: Working demo with mock data

---

### Phase 2: Deepgram Integration (Week 2)

- [ ] Backend API setup (Express.js or Serverless)
- [ ] FFmpeg audio extraction
- [ ] Deepgram API integration
- [ ] Transcript storage (database or files)
- [ ] Real video upload flow
- [ ] Error handling and loading states

**Deliverable**: Full upload-to-search pipeline

---

### Phase 3: Production Ready (Week 3+)

**If staying with Approach A:**
- [ ] Optimize prompt engineering
- [ ] Add caching for repeated queries
- [ ] Implement user authentication
- [ ] Add video management (list, delete)
- [ ] Deploy to production

**If upgrading to Approach B:**
- [ ] Implement chunking strategy
- [ ] Integrate embedding API
- [ ] Setup vector database
- [ ] Implement hybrid search
- [ ] Performance optimization
- [ ] A/B testing search quality

---

## Development Guidelines

### Best Practices

1. **Start with Approach A**
   - Faster validation
   - Lower initial complexity
   - Can migrate to B later

2. **Prompt Engineering**
   - Use clear, structured prompts
   - Request JSON output format
   - Include examples in prompt
   - Iterate based on results

3. **Error Handling**
   - Handle Deepgram API failures
   - Manage Claude API rate limits
   - Validate JSON responses
   - Provide user-friendly error messages

4. **Performance**
   - Cache transcripts
   - Implement request queuing
   - Use streaming for long videos
   - Optimize frontend rendering

5. **Testing**
   - Unit tests for core functions
   - Integration tests for API flow
   - Manual testing with various video types
   - Load testing for production

---

## Security Considerations

- **API Keys**: Store in environment variables, never commit
- **Video Upload**: 
  - Validate file types (MP4, MOV, etc.)
  - Limit file size (e.g., 500MB max)
  - Scan for malware
- **User Data**: 
  - Implement authentication (JWT, OAuth)
  - Encrypt sensitive data
  - GDPR compliance for transcripts
- **Rate Limiting**: 
  - Prevent API abuse
  - Implement per-user quotas
- **CORS**: Configure properly for frontend access

---

## Deployment Architecture

### Development
```
Local Machine:
- React dev server (localhost:3000)
- Node.js API (localhost:5000)
- Local file storage
- Deepgram/Claude APIs (external)
```

### Production (Serverless)
```
Frontend: Vercel / Netlify
Backend: Vercel Functions / AWS Lambda
Storage: AWS S3 / Cloudflare R2
Database: Supabase / PlanetScale
CDN: Cloudflare / AWS CloudFront
```

### Production (Traditional)
```
Frontend: Nginx + Static files
Backend: Node.js + PM2
Storage: AWS S3
Database: PostgreSQL
Load Balancer: AWS ALB / Nginx
```

---

## API Endpoints Specification

### POST /api/upload
Upload video file

**Request**:
```typescript
Content-Type: multipart/form-data
{
  video: File
}
```

**Response**:
```typescript
{
  video_id: string,
  filename: string,
  duration: number,
  size: number,
  status: "uploaded" | "processing" | "ready"
}
```

---

### POST /api/transcribe
Trigger transcription for uploaded video

**Request**:
```typescript
{
  video_id: string,
  language?: "en" | "zh" | "es" // optional
}
```

**Response**:
```typescript
{
  video_id: string,
  transcript_id: string,
  status: "processing" | "completed" | "failed",
  progress?: number, // 0-100
  transcript?: Transcript
}
```

---

### POST /api/query
Search for segments in video

**Request**:
```typescript
{
  video_id: string,
  query: string,
  max_results?: number // default 10
}
```

**Response**:
```typescript
{
  video_id: string,
  query: string,
  segments: [
    {
      text: string,
      start_time: number,
      end_time: number,
      relevance_score: number,
      reason: string
    }
  ],
  total_matches: number
}
```

---

## Monitoring & Analytics

### Key Metrics to Track

1. **Performance**
   - Video upload time
   - Transcription latency (Deepgram)
   - Query response time
   - Search accuracy

2. **Usage**
   - Videos uploaded per day
   - Queries per video
   - Most common query patterns
   - User retention

3. **Costs**
   - Deepgram API costs
   - Claude API costs
   - Storage costs
   - Bandwidth costs

4. **Errors**
   - Failed uploads
   - Transcription errors
   - API timeouts
   - Invalid queries

---

## Future Enhancements

### Phase 4+ Ideas

- [ ] Multi-language support
- [ ] Speaker identification
- [ ] Automatic chapter generation
- [ ] Video summarization
- [ ] Clip export functionality
- [ ] Collaborative annotations
- [ ] Integration with video platforms (YouTube, Vimeo)
- [ ] Mobile app (React Native)
- [ ] Real-time transcription (live video)
- [ ] Custom vocabulary training
- [ ] Sentiment analysis
- [ ] Topic modeling

---

## Appendix

### Sample Transcript Format

```json
{
  "video_id": "vid_abc123",
  "duration": 3600.5,
  "language": "en",
  "created_at": "2025-09-30T10:00:00Z",
  "transcript": {
    "text": "Today we went to Beijing for travel...",
    "words": [
      {
        "word": "Today",
        "start": 0.5,
        "end": 1.2,
        "confidence": 0.98
      },
      {
        "word": "we",
        "start": 1.3,
        "end": 1.8,
        "confidence": 0.95
      }
    ],
    "utterances": [
      {
        "speaker": 0,
        "start": 0.5,
        "end": 10.2,
        "text": "Today we went to Beijing for travel, the weather was great."
      }
    ]
  }
}
```

### Sample Search Response

```json
{
  "video_id": "vid_abc123",
  "query": "find segments about travel",
  "segments": [
    {
      "segment_id": "seg_001",
      "text": "Today we went to Beijing for travel, the weather was great",
      "start_time": 0.5,
      "end_time": 10.2,
      "relevance_score": 0.95,
      "reason": "Explicitly mentions 'travel' and describes a travel experience",
      "speaker": 0,
      "context": {
        "before": "",
        "after": "We visited the Great Wall..."
      }
    },
    {
      "segment_id": "seg_027",
      "text": "Planning our next trip to Japan next month",
      "start_time": 245.8,
      "end_time": 252.3,
      "relevance_score": 0.87,
      "reason": "Discusses future travel plans",
      "speaker": 1,
      "context": {
        "before": "We had so much fun...",
        "after": "I'm really excited about..."
      }
    }
  ],
  "total_matches": 2,
  "search_time_ms": 1250
}
```

---

## Contact & Resources

- **Deepgram Documentation**: https://developers.deepgram.com/
- **Anthropic Claude API**: https://docs.anthropic.com/
- **React Player**: https://www.npmjs.com/package/react-player
- **FFmpeg Documentation**: https://ffmpeg.org/documentation.html

---

**Document Version**: 1.0  
**Last Updated**: September 30, 2025  
**Author**: System Architecture Team