"""SQLite event store + evidence frame writer."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from .anpr import PlateRead
from .config import StorageConfig

SCHEMA = """
CREATE TABLE IF NOT EXISTS plate_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id   TEXT NOT NULL,
    plate       TEXT NOT NULL,
    confidence  REAL NOT NULL,
    ts_utc      TEXT NOT NULL,          -- ISO 8601, UTC
    frame_path  TEXT,                   -- saved evidence JPEG, if enabled
    raw_json    TEXT NOT NULL           -- provider response for this read
);
CREATE INDEX IF NOT EXISTS idx_plate_events_plate ON plate_events (plate, ts_utc);
"""


class EventStore:
    def __init__(self, cfg: StorageConfig):
        self._cfg = cfg
        db_path = Path(cfg.database)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.executescript(SCHEMA)
        self._evidence_dir = Path(cfg.evidence_dir)
        if cfg.save_frames:
            self._evidence_dir.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        camera_id: str,
        read: PlateRead,
        ts: datetime,
        frame_bgr: np.ndarray | None,
    ) -> None:
        frame_path = None
        if self._cfg.save_frames and frame_bgr is not None:
            frame_path = self._save_frame(camera_id, read.plate, ts, frame_bgr)
        self._conn.execute(
            "INSERT INTO plate_events (camera_id, plate, confidence, ts_utc, frame_path, raw_json)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                camera_id,
                read.plate,
                read.confidence,
                ts.isoformat(),
                frame_path,
                json.dumps(read.raw),
            ),
        )
        self._conn.commit()

    def _save_frame(
        self, camera_id: str, plate: str, ts: datetime, frame_bgr: np.ndarray
    ) -> str:
        stamp = ts.strftime("%Y%m%dT%H%M%S%f")
        path = self._evidence_dir / f"{camera_id}_{plate}_{stamp}.jpg"
        cv2.imwrite(str(path), frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return str(path)

    def all_events(self) -> list[sqlite3.Row]:
        self._conn.row_factory = sqlite3.Row
        return self._conn.execute(
            "SELECT * FROM plate_events ORDER BY ts_utc"
        ).fetchall()

    def plate_summary(self) -> list[sqlite3.Row]:
        """One row per plate: sighting count, first/last seen."""
        self._conn.row_factory = sqlite3.Row
        return self._conn.execute(
            """
            SELECT plate,
                   COUNT(*)              AS sightings,
                   MIN(ts_utc)           AS first_seen,
                   MAX(ts_utc)           AS last_seen,
                   ROUND(AVG(confidence), 3) AS avg_confidence
            FROM plate_events
            GROUP BY plate
            ORDER BY first_seen
            """
        ).fetchall()

    def close(self) -> None:
        self._conn.close()
