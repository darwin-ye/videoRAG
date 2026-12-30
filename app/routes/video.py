"""API routes for video operations."""

import uuid
import logging
from functools import lru_cache
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from app.config import settings
from app.models import VideoUploadResponse, TranscribeRequest, TranscribeResponse, QueryRequest, QueryResponse, LibraryQueryRequest, LibraryQueryResponse
from app.services.audio_extractor import AudioExtractor
from app.services.transcription import TranscriptionService
from app.services.search import SearchService
from app.services.embeddings import LocalEmbedder
from app.services.vector_index import VectorIndex

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["video"])

# Initialize services
audio_extractor = AudioExtractor()
transcription_service = TranscriptionService()
search_service = SearchService()


@lru_cache(maxsize=1)
def get_vector_index() -> VectorIndex:
    """Load the embedding model and open the index on first use."""
    return VectorIndex(
        path=settings.INDEX_DIR,
        embedder=LocalEmbedder(settings.EMBEDDING_MODEL),
        model_name=settings.EMBEDDING_MODEL,
        chunk_seconds=settings.CHUNK_SECONDS,
        overlap_seconds=settings.CHUNK_OVERLAP_SECONDS,
    )


@router.post("/upload", response_model=VideoUploadResponse)
async def upload_video(video: UploadFile = File(...)):
    """
    Upload a video file.

    Args:
        video: Video file to upload

    Returns:
        VideoUploadResponse with video metadata

    Raises:
        HTTPException: If upload fails
    """
    try:
        # Validate file format
        file_ext = Path(video.filename).suffix.lower()
        if file_ext not in settings.ALLOWED_VIDEO_FORMATS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file format. Allowed formats: {settings.ALLOWED_VIDEO_FORMATS}"
            )

        # Generate unique video ID
        video_id = str(uuid.uuid4())

        # Save video file
        video_path = settings.UPLOAD_DIR / f"{video_id}{file_ext}"

        # Read and save file
        content = await video.read()
        file_size = len(content)

        # Check file size
        if file_size > settings.MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE / 1024 / 1024}MB"
            )

        with open(video_path, "wb") as f:
            f.write(content)

        logger.info(f"Video uploaded: {video_id}, size: {file_size} bytes")

        # Get video duration
        try:
            duration = audio_extractor.get_video_duration(video_path)
        except Exception as e:
            logger.warning(f"Could not get video duration: {str(e)}")
            duration = None

        return VideoUploadResponse(
            video_id=video_id,
            filename=video.filename,
            duration=duration,
            size=file_size,
            status="uploaded"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_video(request: TranscribeRequest):
    """
    Transcribe video audio to text with timestamps.

    Args:
        request: TranscribeRequest with video_id

    Returns:
        TranscribeResponse with transcript

    Raises:
        HTTPException: If transcription fails
    """
    try:
        # Find video file
        video_path = None
        for fmt in settings.ALLOWED_VIDEO_FORMATS:
            potential_path = settings.UPLOAD_DIR / f"{request.video_id}{fmt}"
            if potential_path.exists():
                video_path = potential_path
                break

        if not video_path:
            raise HTTPException(
                status_code=404,
                detail=f"Video not found: {request.video_id}"
            )

        # Extract audio
        audio_path = settings.UPLOAD_DIR / f"{request.video_id}.mp3"
        logger.info(f"Extracting audio from {video_path}")
        audio_extractor.extract_audio(video_path, audio_path)

        # Transcribe audio
        logger.info(f"Transcribing audio: {audio_path}")
        transcript = transcription_service.transcribe_audio(audio_path)

        # Save transcript
        transcript_path = settings.TRANSCRIPT_DIR / f"{request.video_id}.json"
        transcription_service.save_transcript(transcript, transcript_path)

        # Index for library search. Transcription costs money, so a failure here
        # must not lose the result: the video can be indexed again later.
        try:
            get_vector_index().index_video(request.video_id, transcript)
        except Exception:
            logger.exception(f"Indexing failed for video: {request.video_id}")

        logger.info(f"Transcription completed for video: {request.video_id}")

        return TranscribeResponse(
            video_id=request.video_id,
            transcript_id=request.video_id,
            status="completed",
            transcript=transcript
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Transcription error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")


@router.post("/query", response_model=QueryResponse)
async def query_segments(request: QueryRequest):
    """
    Search for relevant segments in video transcript.

    Args:
        request: QueryRequest with video_id and query

    Returns:
        QueryResponse with matched segments

    Raises:
        HTTPException: If query fails
    """
    try:
        # Load transcript
        transcript_path = settings.TRANSCRIPT_DIR / f"{request.video_id}.json"

        if not transcript_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Transcript not found for video: {request.video_id}. Please transcribe the video first."
            )

        logger.info(f"Loading transcript for video: {request.video_id}")
        transcript = transcription_service.load_transcript(transcript_path)

        # Search segments
        logger.info(f"Searching segments for query: '{request.query}'")
        segments = search_service.search_segments(
            transcript=transcript,
            query=request.query,
            max_results=request.max_results
        )

        return QueryResponse(
            video_id=request.video_id,
            query=request.query,
            segments=segments,
            total_matches=len(segments)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Query error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@router.post("/index")
def index_library():
    """Index every saved transcript again. Returns the chunk count per video."""
    index = get_vector_index()
    return {
        path.stem: index.index_video(path.stem, transcription_service.load_transcript(path))
        for path in sorted(settings.TRANSCRIPT_DIR.glob("*.json"))
    }


@router.post("/search", response_model=LibraryQueryResponse)
def search_library(request: LibraryQueryRequest):
    """Search all transcribed videos: vector search first, then Claude."""
    transcripts = {
        path.stem: transcription_service.load_transcript(path)
        for path in sorted(settings.TRANSCRIPT_DIR.glob("*.json"))
    }
    try:
        result = search_service.search_vector(
            transcripts,
            get_vector_index(),
            request.query,
            k=settings.RETRIEVAL_K,
            max_results=request.max_results,
            context_seconds=settings.CONTEXT_SECONDS,
        )
    except Exception as e:
        logger.exception("Library search failed")
        raise HTTPException(status_code=500, detail=f"Search failed: {e}")
    return LibraryQueryResponse(
        query=request.query, segments=result.segments, total_matches=len(result.segments)
    )
