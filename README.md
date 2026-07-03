# Parking ANPR — Phase 1 Proof of Concept

Pipeline: **camera feed → frame sampler → ANPR (plate read) → timestamped event log (SQLite) + evidence frames**.

This is the Phase 1 deliverable from the project roadmap: prove that plates can be
read reliably from your actual camera angles, and log every sighting with a
timestamp so read accuracy can be measured day vs night.

## What it does

- Samples frames from a **RTSP stream**, a **video file**, or a **folder of images**
  (so you can test with recorded footage before touching a live camera).
- Sends each frame to an ANPR provider:
  - `platerecognizer` — [Plate Recognizer](https://platerecognizer.com/) cloud API
    (free tier: 2,500 lookups/month, good AU plate support)
  - `mock` — fake provider that returns deterministic plates, for testing the
    pipeline end-to-end with zero cost and no API key
- Stores every plate sighting in SQLite (`plate`, `confidence`, `camera`, UTC
  timestamp, path to the saved frame, raw API response).
- Saves the sampled frame as a JPEG next to the event — this becomes the seed of
  the evidence chain in later phases.
- `report` command summarises sightings per plate (first seen / last seen / dwell
  time) and can flag plates that exceeded a time limit — a preview of the Phase 2
  session tracker.

## Setup

```powershell
cd "C:\Ai Projects\parking-anpr-poc"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy config.example.yaml config.yaml
# edit config.yaml — set your camera source and (optionally) Plate Recognizer API key
```

## Running

```powershell
# Run the capture loop (Ctrl+C to stop)
python -m anpr_poc run --config config.yaml

# Show every logged sighting
python -m anpr_poc report --config config.yaml

# Preview overstay detection: plates seen for longer than 60 minutes
python -m anpr_poc report --config config.yaml --limit-minutes 60
```

### Testing without a camera

1. Leave `provider: mock` in `config.yaml`.
2. Point `camera.source` at a folder of JPEG/PNG images, or any `.mp4` file.
3. Run — you'll see fake plates flow through the full pipeline into the DB.

### Testing with real footage (the actual Phase 1 goal)

1. Record short clips **from the real intended camera positions** at different
   times of day (midday, dusk, night with street lighting).
2. Sign up for a free Plate Recognizer key, set `provider: platerecognizer` and
   the `api_key` in `config.yaml`.
3. Run against each clip, then compare the report against a manual count of the
   plates visible in the footage. That ratio is your read-accuracy number —
   the go/no-go metric for camera placement.

## Project layout

```
anpr_poc/
  __main__.py    CLI entry point (run / report)
  config.py      YAML config loading + validation
  capture.py     Frame sources: RTSP / video file / image folder
  anpr.py        ANPR providers: Plate Recognizer client + mock
  storage.py     SQLite event store + evidence frame writer
  runner.py      Main capture loop
  report.py      Sightings summary + overstay preview
```

## Out of scope for Phase 1 (deliberately)

- Session tracking / fuzzy plate matching (Phase 2)
- Rules engine, zones, permits (Phase 2)
- Review dashboard, infringement packaging, council integration (Phases 2–4)
