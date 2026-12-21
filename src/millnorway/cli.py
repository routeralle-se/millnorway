"""Command line interface."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import time
from collections.abc import Sequence

from .client import MillAuthError, MillClient, MillError
from .sense import Sense

MIN_INTERVAL = 60
UNITS = {"temperature": "°C", "humidity": "%", "eco2": "ppm", "tvoc": "ppb", "battery": "%"}


def format_sense(sense: Sense, mode: str) -> str:
    if mode == "raw":
        return json.dumps(sense.raw, indent=2, ensure_ascii=False)
    values = sense.to_dict()
    if mode == "json":
        return json.dumps(values, ensure_ascii=False)
    lines = [
        f"{sense.name} ({sense.model}), room: {sense.room or '-'}, "
        f"connected: {sense.connected}, measured: {values['measured_at']}"
    ]
    lines += [f"  {k:<12}{values[k]} {u}" for k, u in UNITS.items() if values[k] is not None]
    return "\n".join(lines)


def ask_login() -> tuple[str, str]:
    user = os.environ.get("MILL_USER")
    if not user:
        # Prompt on stderr so that piped output stays clean.
        print("Mill login (email): ", end="", file=sys.stderr, flush=True)
        user = input()
    return user, os.environ.get("MILL_PASSWORD") or getpass.getpass("Mill password: ")


def interval(text: str) -> int:
    seconds = int(text)
    if seconds < MIN_INTERVAL:
        raise argparse.ArgumentTypeError(f"must be at least {MIN_INTERVAL}")
    return seconds


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="millnorway",
        description="Read Mill devices through Mill's cloud API.",
        epilog="Set MILL_USER and MILL_PASSWORD to skip the login prompt.",
    )
    products = parser.add_subparsers(dest="product", metavar="PRODUCT", required=True)
    sense = products.add_parser("sense", help="Mill Sense air quality sensor")
    output = sense.add_mutually_exclusive_group()
    output.add_argument("--json", dest="mode", action="store_const", const="json", default="text",
                        help="one JSON object per device per line")
    output.add_argument("--raw", dest="mode", action="store_const", const="raw",
                        help="everything Mill returns (includes device IDs)")
    sense.add_argument("--watch", type=interval, metavar="SECONDS",
                       help=f"repeat at this interval (minimum {MIN_INTERVAL})")
    args = parser.parse_args(argv)

    try:
        client = MillClient(*ask_login())
    except EOFError:
        print("No login given. Set MILL_USER and MILL_PASSWORD.", file=sys.stderr)
        return 1

    succeeded = False
    while True:
        try:
            devices = client.sense_devices()
            succeeded = True
            for device in devices:
                print(format_sense(device, args.mode), flush=True)
            if not devices:
                print("Signed in, but found no Mill Sense on this account.", file=sys.stderr)
        except MillError as err:
            print(f"Mill API error: {err}", file=sys.stderr)
            # Never keep retrying a rejected login.
            if not args.watch or not succeeded or isinstance(err, MillAuthError):
                return 1
        if not args.watch:
            return 0
        time.sleep(args.watch)


def run() -> None:
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
