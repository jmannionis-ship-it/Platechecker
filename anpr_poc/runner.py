"""Main capture loop: frames in → plates out → events stored."""
from __future__ import annotations

import logging

from .anpr import create_provider
from .capture import open_source
from .config import Config
from .storage import EventStore

log = logging.getLogger(__name__)


def run(cfg: Config) -> None:
    provider = create_provider(cfg.anpr)
    store = EventStore(cfg.storage)
    frames = open_source(cfg.camera.source, cfg.camera.sample_interval_seconds)

    log.info(
        "Starting capture: camera=%s source=%s provider=%s interval=%.0fs",
        cfg.camera.id,
        cfg.camera.source,
        cfg.anpr.provider,
        cfg.camera.sample_interval_seconds,
    )
    frames_seen = 0
    reads_logged = 0
    try:
        for frame, ts in frames:
            frames_seen += 1
            reads = provider.read_plates(frame)
            if not reads:
                log.info("[frame %d] no plates read", frames_seen)
            for read in reads:
                store.record(cfg.camera.id, read, ts, frame)
                reads_logged += 1
                log.info(
                    "[frame %d] plate=%s confidence=%.2f ts=%s",
                    frames_seen,
                    read.plate,
                    read.confidence,
                    ts.isoformat(timespec="seconds"),
                )
    except KeyboardInterrupt:
        log.info("Stopped by user")
    finally:
        store.close()
        log.info("Done: %d frames sampled, %d plate reads logged", frames_seen, reads_logged)
