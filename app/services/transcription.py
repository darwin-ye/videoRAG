"""Transcription service using Deepgram API."""

import json
import logging
from pathlib import Path
from typing import Dict, Any
from deepgram import DeepgramClient, PrerecordedOptions, FileSource
from app.config import settings
from app.models import Transcript, TranscriptWord, TranscriptUtterance

logger = logging.getLogger(__name__)


class TranscriptionService:
    """Service for transcribing audio using Deepgram."""

    def __init__(self):
        """Initialize Deepgram client."""
        if not settings.DEEPGRAM_API_KEY:
            raise ValueError("DEEPGRAM_API_KEY is not set")
        self.client = DeepgramClient(settings.DEEPGRAM_API_KEY)

    def transcribe_audio(self, audio_path: Path) -> Transcript:
        """
        Transcribe audio file using Deepgram.

        Args:
            audio_path: Path to audio file

        Returns:
            Transcript object with words and timestamps

        Raises:
            Exception: If transcription fails
        """
        try:
            logger.info(f"Starting transcription for {audio_path}")

            # Read audio file
            with open(audio_path, "rb") as audio_file:
                buffer_data = audio_file.read()

            payload: FileSource = {
                "buffer": buffer_data,
            }

            # Configure Deepgram options
            options = PrerecordedOptions(
                model=settings.DEEPGRAM_MODEL,
                language=settings.DEEPGRAM_LANGUAGE,
                punctuate=True,
                utterances=True,
                smart_format=True,
            )

            # Make transcription request
            response = self.client.listen.prerecorded.v("1").transcribe_file(
                payload, options
            )

            # Parse response
            transcript = self._parse_deepgram_response(response.to_dict())

            logger.info(f"Transcription completed successfully for {audio_path}")
            return transcript

        except Exception as e:
            logger.error(f"Transcription error: {str(e)}")
            raise Exception(f"Failed to transcribe audio: {str(e)}")

    def _parse_deepgram_response(self, response: Dict[str, Any]) -> Transcript:
        """
        Parse Deepgram API response into Transcript model.

        Args:
            response: Raw Deepgram API response

        Returns:
            Transcript object
        """
        try:
            results = response.get("results", {})
            channels = results.get("channels", [])

            if not channels:
                raise ValueError("No transcription data in response")

            channel = channels[0]
            alternatives = channel.get("alternatives", [])

            if not alternatives:
                raise ValueError("No alternatives in transcription")

            alternative = alternatives[0]

            # Extract full transcript text
            transcript_text = alternative.get("transcript", "")

            # Extract words with timestamps
            words = []
            for word_data in alternative.get("words", []):
                word = TranscriptWord(
                    word=word_data.get("punctuated_word") or word_data.get("word", ""),
                    start=word_data.get("start", 0.0),
                    end=word_data.get("end", 0.0),
                    confidence=word_data.get("confidence", 0.0)
                )
                words.append(word)

            # Extract utterances if available
            utterances = []
            for utt_data in results.get("utterances", []):
                utterance = TranscriptUtterance(
                    speaker=utt_data.get("speaker", 0),
                    start=utt_data.get("start", 0.0),
                    end=utt_data.get("end", 0.0),
                    text=utt_data.get("transcript", "")
                )
                utterances.append(utterance)

            return Transcript(
                text=transcript_text,
                words=words,
                utterances=utterances if utterances else None
            )

        except Exception as e:
            logger.error(f"Error parsing Deepgram response: {str(e)}")
            raise Exception(f"Failed to parse transcription response: {str(e)}")

    def save_transcript(self, transcript: Transcript, output_path: Path) -> None:
        """
        Save transcript to JSON file.

        Args:
            transcript: Transcript object to save
            output_path: Path to save transcript JSON
        """
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(transcript.model_dump(), f, indent=2, ensure_ascii=False)
            logger.info(f"Transcript saved to {output_path}")
        except Exception as e:
            logger.error(f"Error saving transcript: {str(e)}")
            raise

    def load_transcript(self, transcript_path: Path) -> Transcript:
        """
        Load transcript from JSON file.

        Args:
            transcript_path: Path to transcript JSON file

        Returns:
            Transcript object
        """
        try:
            with open(transcript_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return Transcript(**data)
        except Exception as e:
            logger.error(f"Error loading transcript: {str(e)}")
            raise Exception(f"Failed to load transcript: {str(e)}")
