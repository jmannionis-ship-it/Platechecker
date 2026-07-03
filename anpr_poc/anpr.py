"""ANPR providers.

PlateRecognizerProvider — cloud API (https://docs.platerecognizer.com/)
MockProvider           — deterministic fake reads for pipeline testing
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np
import requests

from .config import AnprConfig

log = logging.getLogger(__name__)


@dataclass
class PlateRead:
    plate: str          # normalised: uppercase, no spaces
    confidence: float   # 0.0 - 1.0
    raw: dict           # provider response for this read (kept for evidence)


class AnprProvider(Protocol):
    def read_plates(self, frame_bgr: np.ndarray) -> list[PlateRead]: ...


def create_provider(cfg: AnprConfig) -> AnprProvider:
    if cfg.provider == "platerecognizer":
        return PlateRecognizerProvider(
            api_key=cfg.platerecognizer.api_key,
            regions=cfg.platerecognizer.regions,
            min_confidence=cfg.platerecognizer.min_confidence,
        )
    return MockProvider()


class PlateRecognizerProvider:
    URL = "https://api.platerecognizer.com/v1/plate-reader/"

    def __init__(self, api_key: str, regions: list[str], min_confidence: float):
        self._session = requests.Session()
        self._session.headers["Authorization"] = f"Token {api_key}"
        self._regions = regions
        self._min_confidence = min_confidence

    def read_plates(self, frame_bgr: np.ndarray) -> list[PlateRead]:
        ok, jpeg = cv2.imencode(".jpg", frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            log.error("Failed to encode frame as JPEG")
            return []
        try:
            resp = self._session.post(
                self.URL,
                data={"regions": self._regions},
                files={"upload": ("frame.jpg", jpeg.tobytes(), "image/jpeg")},
                timeout=30,
            )
        except requests.RequestException as exc:
            log.error("Plate Recognizer request failed: %s", exc)
            return []
        if resp.status_code == 429:
            log.warning("Plate Recognizer rate limit hit (429) — frame skipped")
            return []
        if resp.status_code not in (200, 201):
            log.error("Plate Recognizer error %d: %s", resp.status_code, resp.text[:500])
            return []

        reads = []
        for result in resp.json().get("results", []):
            confidence = float(result.get("score", 0.0))
            plate = str(result.get("plate", "")).upper().replace(" ", "")
            if not plate:
                continue
            if confidence < self._min_confidence:
                log.info("Discarding low-confidence read %s (%.2f)", plate, confidence)
                continue
            reads.append(PlateRead(plate=plate, confidence=confidence, raw=result))
        return reads


class MockProvider:
    """Returns a deterministic fake plate per frame so repeated runs are comparable.

    The plate is derived from a hash of the frame contents: the same test
    image always produces the same plate, and a small pool of plates means
    some repeat across frames — enough to exercise the dwell-time report.
    """

    _POOL = ["ABC123", "XYZ789", "1QT4GH", "DEF456", "GHI012", "SAM320"]

    def read_plates(self, frame_bgr: np.ndarray) -> list[PlateRead]:
        digest = hashlib.sha256(frame_bgr.tobytes()).digest()
        plate = self._POOL[digest[0] % len(self._POOL)]
        confidence = 0.85 + (digest[1] % 15) / 100.0
        raw = {"mock": True, "plate": plate, "score": confidence}
        log.debug("Mock read: %s", json.dumps(raw))
        return [PlateRead(plate=plate, confidence=confidence, raw=raw)]
