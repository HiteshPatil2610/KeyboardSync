"""Command line entry point for screen-color dry runs."""

from __future__ import annotations

import argparse
import json
import sys
import time

from keyboardsync.backend import ConsoleDryRunBackend
from keyboardsync.capture import MonitorCapture
from keyboardsync.pipeline import ColorPipeline
from keyboardsync.policies import create_policy


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keyboardsync",
        description="Map the bottom screen band to keyboard zones (dry-run only).",
    )
    parser.add_argument("--mode", choices=("bottom-band", "uniform"), default="bottom-band")
    parser.add_argument(
        "--band-height",
        type=float,
        default=0.125,
        help="Screen height fraction to sample (0.10 to 0.15; default 0.125).",
    )
    parser.add_argument(
        "--picker",
        choices=("dominant", "average"),
        default="dominant",
        help="Choose the most frequent quantized color or the cell average.",
    )
    parser.add_argument("--monitor", type=int, default=1)
    parser.add_argument("--zones", type=int, default=24)
    parser.add_argument("--fps", type=float, default=10.0)
    parser.add_argument(
        "--frames",
        type=int,
        default=1,
        help="Number of frames; 0 runs continuously until Ctrl+C.",
    )
    parser.add_argument("--smoothing", type=float, default=0.35)
    parser.add_argument("--list-monitors", action="store_true")
    return parser


def main() -> int:
    parser = _parser()
    args = parser.parse_args()

    if args.list_monitors:
        print(json.dumps(MonitorCapture.list_monitors(), indent=2))
        return 0
    if args.zones < 1:
        parser.error("--zones must be at least 1")
    if args.fps <= 0:
        parser.error("--fps must be greater than 0")
    if not 0.10 <= args.band_height <= 0.15:
        parser.error("--band-height must be between 0.10 and 0.15")
    if args.frames < 0:
        parser.error("--frames cannot be negative")
    if not 0.0 <= args.smoothing <= 1.0:
        parser.error("--smoothing must be between 0 and 1")

    pipeline = ColorPipeline(
        policy=create_policy(args.mode, args.band_height, args.picker),
        output=ConsoleDryRunBackend(),
        zone_count=args.zones,
        smoothing=args.smoothing,
    )
    period = 1.0 / args.fps
    remaining = args.frames

    try:
        with MonitorCapture(args.monitor) as capture:
            while True:
                frame_started = time.perf_counter()
                pipeline.process(capture.grab())
                if remaining > 0:
                    remaining -= 1
                    if remaining == 0:
                        break
                time.sleep(max(0.0, period - (time.perf_counter() - frame_started)))
    except KeyboardInterrupt:
        return 130
    except (OSError, RuntimeError, ValueError) as error:
        print(f"keyboardsync: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
