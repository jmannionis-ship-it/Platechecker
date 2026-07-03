"""Load and validate config.yaml."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class CameraConfig:
    id: str
    source: str
    sample_interval_seconds: float = 30.0


@dataclass
class PlateRecognizerConfig:
    api_key: str = ""
    regions: list[str] = field(default_factory=lambda: ["au"])
    min_confidence: float = 0.7


@dataclass
class AnprConfig:
    provider: str = "mock"
    platerecognizer: PlateRecognizerConfig = field(default_factory=PlateRecognizerConfig)


@dataclass
class StorageConfig:
    database: str = "data/plates.db"
    evidence_dir: str = "evidence"
    save_frames: bool = True


@dataclass
class Config:
    camera: CameraConfig
    anpr: AnprConfig
    storage: StorageConfig


def load_config(path: str | Path) -> Config:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Config file not found: {path}. Copy config.example.yaml to config.yaml first."
        )
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    cam_raw = raw.get("camera") or {}
    if not cam_raw.get("source"):
        raise ValueError("config: camera.source is required")
    camera = CameraConfig(
        id=str(cam_raw.get("id", "cam-01")),
        source=str(cam_raw["source"]),
        sample_interval_seconds=float(cam_raw.get("sample_interval_seconds", 30)),
    )

    anpr_raw = raw.get("anpr") or {}
    pr_raw = anpr_raw.get("platerecognizer") or {}
    anpr = AnprConfig(
        provider=str(anpr_raw.get("provider", "mock")).lower(),
        platerecognizer=PlateRecognizerConfig(
            api_key=str(pr_raw.get("api_key", "")),
            regions=list(pr_raw.get("regions", ["au"])),
            min_confidence=float(pr_raw.get("min_confidence", 0.7)),
        ),
    )
    if anpr.provider not in ("mock", "platerecognizer"):
        raise ValueError(f"config: unknown anpr.provider '{anpr.provider}'")
    if anpr.provider == "platerecognizer" and not anpr.platerecognizer.api_key.strip():
        raise ValueError("config: anpr.platerecognizer.api_key is required for this provider")

    st_raw = raw.get("storage") or {}
    storage = StorageConfig(
        database=str(st_raw.get("database", "data/plates.db")),
        evidence_dir=str(st_raw.get("evidence_dir", "evidence")),
        save_frames=bool(st_raw.get("save_frames", True)),
    )

    return Config(camera=camera, anpr=anpr, storage=storage)
