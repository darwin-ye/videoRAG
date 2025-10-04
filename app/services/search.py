"""Search service using Claude API for segment matching."""

import json
import logging
from typing import List
from anthropic import Anthropic
from app.config import settings
from app.models import Transcript, SearchSegment

logger = logging.getLogger(__name__)


class SearchService:
    """Service for searching video segments using Claude API (Approach A)."""

    def __init__(self):
        """Initialize Anthropic client."""
        if not settings.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        self.client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    def search_segments(
        self,
        transcript: Transcript,
        query: str,
        max_results: int = 10
    ) -> List[SearchSegment]:
        """
        Search for relevant segments in transcript using Claude API.

        Args:
            transcript: Transcript object with words and timestamps
            query: User's search query
            max_results: Maximum number of results to return

        Returns:
            List of SearchSegment objects

        Raises:
            Exception: If search fails
        """
        try:
            logger.info(f"Searching for query: '{query}'")

            # Format transcript with timestamps
            formatted_transcript = self._format_transcript_for_prompt(transcript)

            # Create prompt for Claude
            prompt = self._create_search_prompt(formatted_transcript, query, max_results)

            # Call Claude API
            response = self.client.messages.create(
                model=settings.CLAUDE_MODEL,
                max_tokens=settings.CLAUDE_MAX_TOKENS,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )

            # Parse response
            segments = self._parse_claude_response(response.content[0].text)

            logger.info(f"Found {len(segments)} segments for query: '{query}'")
            return segments

        except Exception as e:
            logger.error(f"Search error: {str(e)}")
            raise Exception(f"Failed to search segments: {str(e)}")

    def _format_transcript_for_prompt(self, transcript: Transcript) -> str:
        """
        Format transcript with timestamps for Claude prompt.

        Args:
            transcript: Transcript object

        Returns:
            Formatted transcript string
        """
        # Use utterances if available, otherwise chunk words into segments
        if transcript.utterances:
            formatted_lines = []
            for utt in transcript.utterances:
                formatted_lines.append(
                    f"[{utt.start:.1f}s - {utt.end:.1f}s] {utt.text}"
                )
            return "\n".join(formatted_lines)
        else:
            # Fallback: create segments from words (group by ~10 second intervals)
            formatted_lines = []
            current_segment = {
                "start": 0,
                "end": 0,
                "words": []
            }

            for word in transcript.words:
                if current_segment["words"] and word.start - current_segment["start"] > 10:
                    # Finish current segment
                    text = " ".join(current_segment["words"])
                    formatted_lines.append(
                        f"[{current_segment['start']:.1f}s - {current_segment['end']:.1f}s] {text}"
                    )
                    # Start new segment
                    current_segment = {
                        "start": word.start,
                        "end": word.end,
                        "words": [word.word]
                    }
                else:
                    if not current_segment["words"]:
                        current_segment["start"] = word.start
                    current_segment["end"] = word.end
                    current_segment["words"].append(word.word)

            # Add last segment
            if current_segment["words"]:
                text = " ".join(current_segment["words"])
                formatted_lines.append(
                    f"[{current_segment['start']:.1f}s - {current_segment['end']:.1f}s] {text}"
                )

            return "\n".join(formatted_lines)

    def _create_search_prompt(
        self,
        formatted_transcript: str,
        query: str,
        max_results: int
    ) -> str:
        """
        Create prompt for Claude API.

        Args:
            formatted_transcript: Transcript with timestamps
            query: User's search query
            max_results: Maximum number of results

        Returns:
            Formatted prompt string
        """
        prompt = f"""You are a video segment retrieval assistant. Your task is to find all relevant segments in a video transcript that match the user's query.

<transcript>
{formatted_transcript}
</transcript>

User Query: "{query}"

Task: Find the most relevant segments that match the user's query. Return ONLY a valid JSON object (no markdown, no code blocks, no explanations).

Output Format (JSON only):
{{
  "segments": [
    {{
      "text": "relevant text snippet from transcript",
      "start_time": 0.5,
      "end_time": 3.8,
      "relevance_score": 0.95,
      "reason": "brief explanation of why this segment matches"
    }}
  ]
}}

Important Rules:
- Only include segments with relevance_score > 0.7
- Provide clear reasoning for each match
- Sort by relevance_score descending
- Return at most {max_results} segments
- Relevance scores should be between 0.0 and 1.0
- Use the exact start_time and end_time from the transcript
- Return ONLY valid JSON, no additional text or formatting"""

        return prompt

    def _parse_claude_response(self, response_text: str) -> List[SearchSegment]:
        """
        Parse Claude API response into SearchSegment objects.

        Args:
            response_text: Raw response from Claude

        Returns:
            List of SearchSegment objects

        Raises:
            Exception: If parsing fails
        """
        try:
            # Try to parse as JSON
            data = json.loads(response_text.strip())

            segments = []
            for seg_data in data.get("segments", []):
                segment = SearchSegment(
                    text=seg_data.get("text", ""),
                    start_time=float(seg_data.get("start_time", 0.0)),
                    end_time=float(seg_data.get("end_time", 0.0)),
                    relevance_score=float(seg_data.get("relevance_score", 0.0)),
                    reason=seg_data.get("reason", "")
                )
                segments.append(segment)

            return segments

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Claude response as JSON: {response_text}")
            raise Exception(f"Invalid JSON response from Claude: {str(e)}")
        except Exception as e:
            logger.error(f"Error parsing Claude response: {str(e)}")
            raise Exception(f"Failed to parse search results: {str(e)}")
