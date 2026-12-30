"""``modelturn run`` wraps any command in a turn; ``modelturn status`` shows the queue."""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time

from . import __version__
from .lock import TurnTimeout, status, turn

EXIT_TIMEOUT = 75        # EX_TEMPFAIL: try again later
EXIT_NOT_EXECUTABLE = 126
EXIT_NOT_FOUND = 127


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="modelturn", description=__doc__)
    parser.add_argument("--version", action="version", version=f"modelturn {__version__}")
    commands = parser.add_subparsers(dest="action", required=True)

    run = commands.add_parser("run", help="run a command once a turn is free")
    mode = run.add_mutually_exclusive_group(required=True)
    mode.add_argument("-x", "--exclusive", action="store_true", help="run alone")
    mode.add_argument("-s", "--shared", action="store_true", help="run alongside other shared jobs")
    run.add_argument("--wait", type=float, default=900, help="seconds to wait (default: 900)")
    run.add_argument("--label", help="name shown in status and logs (default: command name)")
    run.add_argument("--dir", help="lock directory (default: $MODELTURN_DIR or ~/.cache/modelturn)")
    run.add_argument("command", nargs=argparse.REMAINDER, metavar="-- command ...")

    show = commands.add_parser("status", help="show running and waiting jobs")
    show.add_argument("--dir", help="lock directory")
    return parser


def _execute(command: list[str], keep: tuple[int, ...]) -> int:
    try:
        # The child inherits the lock, so killing only this wrapper keeps the turn taken.
        child = subprocess.Popen(command, pass_fds=keep)
    except FileNotFoundError:
        print(f"modelturn: command not found: {command[0]}", file=sys.stderr)
        return EXIT_NOT_FOUND
    except PermissionError:
        print(f"modelturn: not executable: {command[0]}", file=sys.stderr)
        return EXIT_NOT_EXECUTABLE
    # Ctrl-C already reaches the child through the terminal; SIGTERM has to be passed on.
    signal.signal(signal.SIGINT, lambda *_: None)
    signal.signal(signal.SIGTERM, lambda *_: child.send_signal(signal.SIGTERM))
    code = child.wait()
    return 128 - code if code < 0 else code


def _run(args) -> int:
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        print("modelturn: no command given", file=sys.stderr)
        return 2
    label = args.label or os.path.basename(command[0])
    try:
        with turn(exclusive=args.exclusive, wait=args.wait, label=label, directory=args.dir) as keep:
            return _execute(command, keep)
    except TurnTimeout as error:
        print(f"modelturn: {error}", file=sys.stderr)
        return EXIT_TIMEOUT
    except KeyboardInterrupt:
        return 130


def _status(args) -> int:
    now = time.time()
    current = status(args.dir)
    rows = [("running", t) for t in current.running] + [("waiting", t) for t in current.waiting]
    if not rows:
        print("idle")
    for state, job in rows:
        mode = "exclusive" if job.exclusive else "shared"
        print(f"{state:8} {mode:10} pid {job.pid:<7} {now - job.since:6.0f}s  {job.label}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return _run(args) if args.action == "run" else _status(args)
