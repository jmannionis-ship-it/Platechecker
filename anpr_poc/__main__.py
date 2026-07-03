"""CLI: python -m anpr_poc {run|report} --config config.yaml"""
from __future__ import annotations

import argparse
import logging
import sys

from .config import load_config


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", default="config.yaml", help="Path to config YAML")
    common.add_argument("-v", "--verbose", action="store_true", help="Debug logging")

    parser = argparse.ArgumentParser(prog="anpr_poc", description="Parking ANPR proof of concept")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("run", help="Start the capture loop", parents=[common])

    report_p = sub.add_parser("report", help="Show logged sightings per plate", parents=[common])
    report_p.add_argument(
        "--limit-minutes",
        type=float,
        default=None,
        help="Flag plates whose dwell time exceeds this many minutes",
    )

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )

    try:
        cfg = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.command == "run":
        from .runner import run

        run(cfg)
    elif args.command == "report":
        from .report import print_report

        print_report(cfg, limit_minutes=args.limit_minutes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
