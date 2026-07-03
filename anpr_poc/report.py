"""Sightings report + overstay preview (a taste of the Phase 2 session tracker).

Dwell time here is simply last_seen - first_seen per plate, which assumes the
car never left in between. Phase 2 replaces this with proper session tracking
(gap detection, fuzzy plate matching); for the PoC it is enough to demonstrate
the overstay concept against test footage.
"""
from __future__ import annotations

from datetime import datetime

from .config import Config
from .storage import EventStore


def _fmt_duration(seconds: float) -> str:
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m {secs:02d}s"


def print_report(cfg: Config, limit_minutes: float | None = None) -> None:
    store = EventStore(cfg.storage)
    try:
        rows = store.plate_summary()
        if not rows:
            print("No plate events logged yet. Run: python -m anpr_poc run --config config.yaml")
            return

        print(f"{'PLATE':<10} {'SIGHTINGS':>9} {'AVG CONF':>9} {'FIRST SEEN (UTC)':<22} {'LAST SEEN (UTC)':<22} {'DWELL':>8}")
        print("-" * 86)
        overstays = []
        for row in rows:
            first = datetime.fromisoformat(row["first_seen"])
            last = datetime.fromisoformat(row["last_seen"])
            dwell_s = (last - first).total_seconds()
            print(
                f"{row['plate']:<10} {row['sightings']:>9} {row['avg_confidence']:>9.3f} "
                f"{first.strftime('%Y-%m-%d %H:%M:%S'):<22} {last.strftime('%Y-%m-%d %H:%M:%S'):<22} "
                f"{_fmt_duration(dwell_s):>8}"
            )
            if limit_minutes is not None and dwell_s > limit_minutes * 60:
                overstays.append((row["plate"], dwell_s))

        if limit_minutes is not None:
            print()
            if overstays:
                print(f"OVERSTAYS (limit {limit_minutes:g} min):")
                for plate, dwell_s in overstays:
                    over_s = dwell_s - limit_minutes * 60
                    print(f"  {plate}: dwell {_fmt_duration(dwell_s)}, {_fmt_duration(over_s)} over the limit")
            else:
                print(f"No plates exceeded the {limit_minutes:g} minute limit.")
    finally:
        store.close()
