"""Exécute une analyse de test dans un processus isolé si la mémoire est limitée."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys

from .media import SpeechSegment, SpeechWord
from .schemas import PublicationReview, Review


def review_for_evaluation(title, description, video_path, thumbnail_path, *, audio_trace=None, publication=False):
    if os.getenv("APP_EVALUATION_ISOLATED", "1" if os.name == "nt" else "0") != "1":
        from .review import review
        return review(title, description, video_path, thumbnail_path, audio_trace=audio_trace, publication=publication)

    request = {"title": title, "description": description,
               "video_path": str(video_path) if video_path else None,
               "thumbnail_path": str(thumbnail_path) if thumbnail_path else None,
               "publication": publication, "trace": audio_trace is not None}
    result = subprocess.run([sys.executable, "-m", "app.evaluation_worker"],
                            input=json.dumps(request, ensure_ascii=False).encode("utf-8"),
                            stdout=subprocess.PIPE, check=True)
    output = json.loads(result.stdout)
    if audio_trace is not None:
        for row in output["trace"]:
            audio_trace.append(SpeechSegment(row["start"], row["end"], row["text"],
                                            tuple(SpeechWord(**word) for word in row["words"])))
    model = PublicationReview if publication else Review
    return model.model_validate(output["report"])


def main():
    from .review import review

    request = json.loads(sys.stdin.buffer.read())
    trace = [] if request["trace"] else None
    video = Path(request["video_path"]) if request["video_path"] else None
    thumbnail = Path(request["thumbnail_path"]) if request["thumbnail_path"] else None
    report = review(request["title"], request["description"], video, thumbnail,
                    audio_trace=trace, publication=request["publication"])
    output = {"report": report.model_dump(mode="json"), "trace": [asdict(row) for row in trace or []]}
    sys.stdout.buffer.write(json.dumps(output, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
