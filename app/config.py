"""Configuration settings for Video RAG application."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Settings:
    """Application settings."""

    # API Keys
    DEEPGRAM_API_KEY: str = os.getenv("DEEPGRAM_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")

    # Server Configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # Storage Configuration
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", "./uploads"))
    TRANSCRIPT_DIR: Path = Path(os.getenv("TRANSCRIPT_DIR", "./transcripts"))
    MAX_UPLOAD_SIZE: int = int(os.getenv("MAX_UPLOAD_SIZE", "524288000"))  # 500MB

    # Application Settings
    DEBUG: bool = os.getenv("DEBUG", "True").lower() == "true"

    # Allowed video formats
    ALLOWED_VIDEO_FORMATS: set = {".mp4", ".mov", ".avi", ".mkv", ".flv", ".wmv"}

    # Deepgram settings
    DEEPGRAM_MODEL: str = "nova-2"
    DEEPGRAM_LANGUAGE: str = "en"

    # Claude settings
    CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-6")
    CLAUDE_EFFORT: str = "medium"
    CLAUDE_MAX_TOKENS: int = 16000  # includes thinking tokens

    # Vector search settings
    INDEX_DIR: Path = Path(os.getenv("INDEX_DIR", "./vector_index"))
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    CHUNK_SECONDS: float = 45
    CHUNK_OVERLAP_SECONDS: float = 15
    RETRIEVAL_K: int = 20
    # Extra transcript sent to Claude before and after each retrieved chunk.
    CONTEXT_SECONDS: float = 0

    def __init__(self):
        """Ensure directories exist."""
        self.UPLOAD_DIR.mkdir(exist_ok=True, parents=True)
        self.TRANSCRIPT_DIR.mkdir(exist_ok=True, parents=True)


settings = Settings()
