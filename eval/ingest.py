"""Transcribe the files in eval/media. Uses Deepgram credit.

    python -m eval.ingest          # list files and total minutes, spend nothing
    python -m eval.ingest --yes    # transcribe files that have no transcript yet

The file name without its extension becomes the video id in questions.json.
Each transcript is also written as readable text for labelling.
"""

import argparse
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ffmpeg

from app.services.audio_extractor import AudioExtractor
from app.services.search import transcript_lines
from app.services.transcription import TranscriptionService
from eval.library import MEDIA_DIR, TRANSCRIPT_DIR


def transcribe(service: TranscriptionService, media: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        audio = AudioExtractor.extract_audio(media, Path(tmp) / "audio.mp3")
        transcript = service.transcribe_audio(audio)
    readable = "\n".join(transcript_lines(transcript))
    (TRANSCRIPT_DIR / f"{media.stem}.txt").write_text(readable, encoding="utf-8")
    # The JSON file marks the video as done, so it is written last.
    service.save_transcript(transcript, TRANSCRIPT_DIR / f"{media.stem}.json")
    return f"{media.stem}: {len(transcript.words)} words"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="spend money and transcribe")
    args = parser.parse_args()

    TRANSCRIPT_DIR.mkdir(exist_ok=True)
    todo = []
    for media in sorted(p for p in MEDIA_DIR.glob("*") if not p.name.startswith(".")):
        minutes = float(ffmpeg.probe(str(media))["format"]["duration"]) / 60
        done = (TRANSCRIPT_DIR / f"{media.stem}.json").exists()
        print(f"{media.name}: {minutes:.1f} min{' (done)' if done else ''}")
        if not done:
            todo.append((media, minutes))
    print(f"To transcribe: {len(todo)} files, {sum(m for _, m in todo):.1f} min")

    if args.yes and todo:
        service = TranscriptionService()
        with ThreadPoolExecutor(3) as pool:
            for line in pool.map(lambda item: transcribe(service, item[0]), todo):
                print(line)


if __name__ == "__main__":
    main()
