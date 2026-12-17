"""Download official MediaPipe models for hand landmarker and selfie segmentation."""

from __future__ import annotations

from pathlib import Path
import urllib.request


MODELS = {
    "hand_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/"
        "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
    ),
    "selfie_segmenter.tflite": (
        "https://storage.googleapis.com/mediapipe-models/"
        "image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite"
    ),
}


def download_models(models_dir: Path) -> None:
    models_dir.mkdir(parents=True, exist_ok=True)
    for filename, url in MODELS.items():
        dest = models_dir / filename
        if dest.exists() and dest.stat().st_size > 100_000:
            print(f"[skip] {dest.name} already exists ({dest.stat().st_size} bytes)")
            continue
        print(f"[download] {filename} ...")
        urllib.request.urlretrieve(url, dest)
        print(f"[done] {dest.name} ({dest.stat().st_size} bytes)")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "assets" / "models"
    download_models(root)
