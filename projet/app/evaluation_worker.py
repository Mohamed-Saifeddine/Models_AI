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
    if video_path:
        # Each native inference library runs in its own process on constrained machines.
        audio = run_worker({**request, "title": "", "description": "", "analyse_visual": False})
        visual = run_worker({**request, "trace": False, "analyse_audio": False})
        output = combine(audio, visual)
    else:
        output = run_worker(request)
    report, trace = parse_output(output, publication)
    if audio_trace is not None:
        audio_trace.extend(trace)
    return report


def combine(audio, visual):
    return {
        "report": {
            "alertes": sorted(audio["report"]["alertes"] + visual["report"]["alertes"],
                              key=lambda alert: (alert["debut_s"] is not None,
                                                 alert["debut_s"] or 0, alert["categorie"])),
            "controles": [visual["report"]["controles"][0]]
                         + audio["report"]["controles"][1:] + visual["report"]["controles"][1:],
            "duree_s": visual["report"]["duree_s"],
        },
        "trace": audio["trace"],
    }


def parse_output(output, publication):
    trace = [
        SpeechSegment(row["start"], row["end"], row["text"], tuple(SpeechWord(**word) for word in row["words"]))
        for row in output["trace"]
    ]
    model = PublicationReview if publication else Review
    return model.model_validate(output["report"]), trace


def review_batch_for_evaluation(jobs, *, publication=False, trace=False):
    if os.getenv("APP_EVALUATION_ISOLATED", "1" if os.name == "nt" else "0") != "1":
        results = []
        for job in jobs:
            segments = []
            report = review_for_evaluation(*job, audio_trace=segments if trace else None, publication=publication)
            results.append((report, segments))
        return results

    requests = [
        {"title": title, "description": description, "video_path": str(video) if video else None,
         "thumbnail_path": str(thumbnail) if thumbnail else None, "publication": publication, "trace": trace}
        for title, description, video, thumbnail in jobs
    ]
    audio_requests = [{**request, "title": "", "description": "", "analyse_visual": False} for request in requests]
    visual_requests = [{**request, "trace": False, "analyse_audio": False} for request in requests]
    audio = run_batch(audio_requests)
    visual = run_batch(visual_requests)
    return [parse_output(combine(left, right), publication) for left, right in zip(audio, visual, strict=True)]


def run_batch(requests):
    try:
        return run_worker(requests)
    except subprocess.CalledProcessError:
        # A failed native process is discarded; the same inputs can be evaluated one at a time.
        return [run_worker(request) for request in requests]



def run_worker(request):
    result = subprocess.run([sys.executable, "-m", "app.evaluation_worker"],
                            input=json.dumps(request, ensure_ascii=False).encode("utf-8"),
                            stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout)

def evaluate_request(request):
    from .review import review

    trace = [] if request["trace"] else None
    video = Path(request["video_path"]) if request["video_path"] else None
    thumbnail = Path(request["thumbnail_path"]) if request["thumbnail_path"] else None
    report = review(request["title"], request["description"], video, thumbnail,
                    audio_trace=trace, publication=request["publication"],
                    analyse_audio=request.get("analyse_audio", True),
                    analyse_visual=request.get("analyse_visual", True))
    return {"report": report.model_dump(mode="json"), "trace": [asdict(row) for row in trace or []]}


def main():
    request = json.loads(sys.stdin.buffer.read())
    if isinstance(request, list):
        # The entire worker handles one modality, then exits and releases native memory.
        os.environ["APP_LOW_MEMORY"] = "0"
        output = []
        for item in request:
            output.append(evaluate_request(item))
            print(Path(item["video_path"]).stem if item["video_path"] else "miniature",
                  file=sys.stderr, flush=True)
    else:
        output = evaluate_request(request)
    sys.stdout.buffer.write(json.dumps(output, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
