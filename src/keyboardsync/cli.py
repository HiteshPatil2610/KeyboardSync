"""Command line entry point for screen-to-keyboard color mapping."""

from __future__ import annotations

import argparse
import json
import sys
import time

from keyboardsync.backend import (
    ConsoleDryRunBackend,
    LegionC195HIDBackend,
    LegionC195ProfileBackend,
)
from keyboardsync.capture import MonitorCapture
from keyboardsync.models import RGB
from keyboardsync.pipeline import ColorPipeline
from keyboardsync.policies import SolidColorPolicy, create_policy


def _parse_hex_color(value: str) -> RGB:
    hex_color = value.strip().removeprefix("#")
    if len(hex_color) != 6:
        raise argparse.ArgumentTypeError("color must be six hex digits, such as FF0000")
    try:
        channels = tuple(
            int(hex_color[index : index + 2], 16) for index in (0, 2, 4)
        )
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "color must be six hex digits, such as FF0000"
        ) from error
    return RGB(*channels)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keyboardsync",
        description="Map the bottom screen band to one shared or per-zone color.",
    )
    parser.add_argument(
        "--mode",
        choices=("bottom-uniform", "bottom-band", "uniform"),
        default="bottom-uniform",
        help=(
            "bottom-uniform shares one sampled bottom-band color across all zones; "
            "bottom-band analyzes each zone separately; uniform samples the full screen."
        ),
    )
    parser.add_argument(
        "--solid-color",
        type=_parse_hex_color,
        metavar="RRGGBB",
        help="Use this fixed color for every zone instead of analyzing the screen.",
    )
    parser.add_argument(
        "--backend",
        choices=("dry-run", "legion-c195", "legion-c195-profile"),
        default="dry-run",
        help="Output target; dry-run is the safe default.",
    )
    parser.add_argument(
        "--confirm-device",
        action="store_true",
        help="Required acknowledgement before sending reports to the C195 keyboard.",
    )
    parser.add_argument(
        "--confirm-profile-write",
        action="store_true",
        help=(
            "Required acknowledgement that legion-c195-profile changes a saved "
            "lighting profile on the keyboard."
        ),
    )
    parser.add_argument(
        "--profile-id",
        type=int,
        help="Saved profile ID to update (required with legion-c195-profile; capture used 5).",
    )
    parser.add_argument(
        "--c195-direct-refresh",
        choices=("once", "each-frame"),
        default="once",
        help=(
            "Reassert the unverified C195 direct mode once (default) or "
            "before each changed frame."
        ),
    )
    parser.add_argument(
        "--band-height",
        type=float,
        default=0.125,
        help="Screen height fraction to sample (0.10 to 0.15; default 0.125).",
    )
    parser.add_argument(
        "--picker",
        choices=("dominant", "average"),
        default="average",
        help="Choose the cell average (steadier) or its dominant quantized color.",
    )
    parser.add_argument("--monitor", type=int, default=1)
    parser.add_argument("--zones", type=int, default=24)
    parser.add_argument(
        "--reverse-zones",
        action="store_true",
        help="Reverse the left-to-right screen mapping if the keyboard appears mirrored.",
    )
    parser.add_argument("--fps", type=float, default=20.0)
    parser.add_argument(
        "--frames",
        type=int,
        default=1,
        help="Number of frames; 0 runs continuously until Ctrl+C.",
    )
    parser.add_argument(
        "--smoothing",
        type=float,
        default=0.2,
        help="Temporal blend alpha; lower values smooth more (default 0.2).",
    )
    parser.add_argument(
        "--color-deadband",
        type=int,
        default=3,
        help="Ignore filtered per-zone changes smaller than this RGB level (default 3).",
    )
    parser.add_argument("--list-monitors", action="store_true")
    parser.add_argument(
        "--list-hid",
        action="store_true",
        help="List HID interfaces for VID_048D&PID_C195 without writing to them.",
    )
    return parser


def main() -> int:
    parser = _parser()
    args = parser.parse_args()

    if args.list_monitors:
        print(json.dumps(MonitorCapture.list_monitors(), indent=2))
        return 0
    if args.list_hid:
        try:
            devices = LegionC195HIDBackend.enumerate_interfaces()
        except (OSError, RuntimeError, ValueError) as error:
            print(f"keyboardsync: {error}", file=sys.stderr)
            return 2
        # The HID path can contain a device serial; omit it from displayed output.
        for device in devices:
            device.pop("path", None)
        print(json.dumps(devices, indent=2))
        return 0
    hardware_backends = ("legion-c195", "legion-c195-profile")
    if args.backend in hardware_backends and not args.confirm_device:
        parser.error(
            f"--backend {args.backend} sends reports to the keyboard; "
            "add --confirm-device to enable hardware output"
        )
    if args.backend not in hardware_backends and args.confirm_device:
        parser.error("--confirm-device is only valid with a Legion C195 backend")
    if args.backend == "legion-c195-profile" and not args.confirm_profile_write:
        parser.error(
            "--backend legion-c195-profile updates a saved lighting profile; "
            "add --confirm-profile-write to acknowledge that change"
        )
    if args.backend != "legion-c195-profile" and args.confirm_profile_write:
        parser.error(
            "--confirm-profile-write is only valid with --backend legion-c195-profile"
        )
    if args.backend == "legion-c195-profile" and args.profile_id is None:
        parser.error(
            "--backend legion-c195-profile requires --profile-id; the capture used 5"
        )
    if args.backend != "legion-c195-profile" and args.profile_id is not None:
        parser.error("--profile-id is only valid with --backend legion-c195-profile")
    if args.profile_id is not None and not 0 <= args.profile_id <= 255:
        parser.error("--profile-id must be between 0 and 255")
    if args.backend == "legion-c195" and args.zones != LegionC195HIDBackend.ZONE_COUNT:
        parser.error("--backend legion-c195 requires exactly 24 zones")
    if (
        args.backend == "legion-c195-profile"
        and args.zones != LegionC195ProfileBackend.ZONE_COUNT
    ):
        parser.error("--backend legion-c195-profile requires exactly 24 zones")
    if (
        args.backend == "legion-c195-profile"
        and args.solid_color is None
        and args.mode not in ("bottom-uniform", "uniform")
    ):
        parser.error(
            "--backend legion-c195-profile requires a uniform color mode "
            "(--mode bottom-uniform or --mode uniform)"
        )
    if args.zones < 1:
        parser.error("--zones must be at least 1")
    if args.fps <= 0:
        parser.error("--fps must be greater than 0")
    if not 0.10 <= args.band_height <= 0.15:
        parser.error("--band-height must be between 0.10 and 0.15")
    if args.frames < 0:
        parser.error("--frames cannot be negative")
    if (
        args.backend == "legion-c195-profile"
        and args.frames != 1
        and args.fps > 2.0
    ):
        parser.error(
            "the saved-profile report is unverified for rapid updates; "
            "use --fps 2 or lower"
        )
    if not 0.0 <= args.smoothing <= 1.0:
        parser.error("--smoothing must be between 0 and 1")
    if not 0 <= args.color_deadband <= 255:
        parser.error("--color-deadband must be between 0 and 255")

    period = 1.0 / args.fps
    remaining = args.frames

    try:
        if args.backend == "dry-run":
            backend = ConsoleDryRunBackend()
        elif args.backend == "legion-c195":
            backend = LegionC195HIDBackend(
                reassert_direct_mode_each_frame=(
                    args.c195_direct_refresh == "each-frame"
                )
            )
        else:
            assert args.profile_id is not None
            backend = LegionC195ProfileBackend(profile_id=args.profile_id)
        with backend:
            pipeline = ColorPipeline(
                policy=(
                    SolidColorPolicy(args.solid_color)
                    if args.solid_color is not None
                    else create_policy(
                        args.mode,
                        args.band_height,
                        args.picker,
                        reverse_zones=args.reverse_zones,
                    )
                ),
                output=backend,
                zone_count=args.zones,
                smoothing=args.smoothing,
                color_deadband=args.color_deadband,
            )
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
