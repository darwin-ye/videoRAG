"""Audio extraction service using FFmpeg."""

import ffmpeg
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class AudioExtractor:
    """Service for extracting audio from video files."""

    @staticmethod
    def extract_audio(video_path: Path, output_path: Path) -> Path:
        """
        Extract audio from video file.

        Args:
            video_path: Path to input video file
            output_path: Path for output audio file

        Returns:
            Path to extracted audio file

        Raises:
            Exception: If audio extraction fails
        """
        try:
            logger.info(f"Extracting audio from {video_path} to {output_path}")

            # Extract audio using ffmpeg
            stream = ffmpeg.input(str(video_path))
            stream = ffmpeg.output(stream, str(output_path), acodec='libmp3lame', audio_bitrate='192k')
            ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)

            logger.info(f"Audio extracted successfully to {output_path}")
            return output_path

        except ffmpeg.Error as e:
            error_message = e.stderr.decode() if e.stderr else str(e)
            logger.error(f"FFmpeg error during audio extraction: {error_message}")
            raise Exception(f"Failed to extract audio: {error_message}")
        except Exception as e:
            logger.error(f"Unexpected error during audio extraction: {str(e)}")
            raise

    @staticmethod
    def get_video_duration(video_path: Path) -> float:
        """
        Get video duration in seconds.

        Args:
            video_path: Path to video file

        Returns:
            Duration in seconds

        Raises:
            Exception: If unable to get video duration
        """
        try:
            probe = ffmpeg.probe(str(video_path))
            video_info = next(s for s in probe['streams'] if s['codec_type'] == 'video')
            duration = float(probe['format']['duration'])
            return duration

        except Exception as e:
            logger.error(f"Error getting video duration: {str(e)}")
            raise Exception(f"Failed to get video duration: {str(e)}")
