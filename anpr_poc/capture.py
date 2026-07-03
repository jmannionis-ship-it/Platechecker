"""Frame sources: RTSP stream, video file, or a folder of still images.

Each source yields (frame_bgr, capture_time_utc) tuples at the configured
sample interval. Video files are skipped through at the sample interval to
simulate a live feed, so a 10-minute clip yields the same number of frames a
live camera would have produced.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

Frame = tuple[np.ndarray, datetime]


def open_source(source: str, interval_seconds: float) -> Iterator[Frame]:
    """Return a frame iterator appropriate for the configured source."""
    path = Path(source)
    if path.is_dir():
        return _image_folder_frames(path)
    if source.lower().startswith(("rtsp://", "rtmp://", "http://", "https://")):
        return _live_stream_frames(source, interval_seconds)
    if path.is_file():
        return _video_file_frames(path, interval_seconds)
    raise FileNotFoundError(f"Camera source not found: {source}")


def _image_folder_frames(folder: Path) -> Iterator[Frame]:
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
    if not files:
        raise FileNotFoundError(f"No images found in {folder}")
    log.info("Image folder source: %d images in %s", len(files), folder)
    for p in files:
        frame = cv2.imread(str(p))
        if frame is None:
            log.warning("Could not read image %s, skipping", p)
            continue
        yield frame, datetime.now(timezone.utc)


def _video_file_frames(path: Path, interval_seconds: float) -> Iterator[Frame]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, int(round(fps * interval_seconds)))
    log.info("Video file source: %s (%.1f fps, sampling every %d frames)", path, fps, step)
    try:
        index = 0
        while True:
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = cap.read()
            if not ok:
                return
            yield frame, datetime.now(timezone.utc)
            index += step
    finally:
        cap.release()


def _live_stream_frames(url: str, interval_seconds: float) -> Iterator[Frame]:
    """Connect to a live stream, grabbing the freshest frame every interval.

    Frames are drained continuously between samples — letting them queue in
    the decoder buffer would make each sample minutes stale.
    """
    while True:  # reconnect loop
        cap = cv2.VideoCapture(url)
        if not cap.isOpened():
            log.warning("Could not connect to %s, retrying in 10s", url)
            time.sleep(10)
            continue
        log.info("Connected to stream %s", url)
        try:
            next_sample = time.monotonic()
            while True:
                ok = cap.grab()
                if not ok:
                    log.warning("Stream dropped, reconnecting in 5s")
                    time.sleep(5)
                    break
                if time.monotonic() >= next_sample:
                    ok, frame = cap.retrieve()
                    if ok:
                        yield frame, datetime.now(timezone.utc)
                    next_sample = time.monotonic() + interval_seconds
        finally:
            cap.release()
