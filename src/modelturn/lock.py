"""Shared/exclusive turns between processes, with priority for waiting exclusive jobs.

Everything is an ``flock``, so the kernel releases it when a process dies. There are
no pid files to go stale.

    lock        the turn itself: LOCK_SH for shared jobs, LOCK_EX for exclusive ones
    waiting/    one locked file per waiting job; shared jobs stand back while any
                waiting file is exclusive
    running/    one locked file per job holding a turn (used by ``status``)
    turns.log   one line per turn: time, pid, label, mode, waited, held, result
"""
from __future__ import annotations

import fcntl
import itertools
import json
import os
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

POLL_SECONDS = 0.2
LOG_MAX_BYTES = 1_000_000
_serial = itertools.count()


class TurnTimeout(TimeoutError):
    """No turn became free within ``wait`` seconds."""


@dataclass(frozen=True)
class Turn:
    pid: int
    label: str
    exclusive: bool
    since: float


@dataclass(frozen=True)
class Status:
    running: list[Turn]
    waiting: list[Turn]


def _directory(directory: str | os.PathLike | None) -> Path:
    chosen = directory or os.environ.get("MODELTURN_DIR") or "~/.cache/modelturn"
    return Path(chosen).expanduser()


def _try_flock(fd: int, operation: int) -> bool:
    try:
        fcntl.flock(fd, operation | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False


class _Tag:
    """A file that describes one job and stays locked for as long as the job lives."""

    def __init__(self, folder: Path, label: str, exclusive: bool):
        name = f"{os.getpid()}-{time.time_ns()}-{next(_serial)}"
        self.path = folder / name
        draft = folder / f".{name}"
        self.fd = os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        info = {"pid": os.getpid(), "label": label, "exclusive": exclusive, "since": time.time()}
        os.write(self.fd, json.dumps(info).encode())
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        draft.rename(self.path)          # visible only once it is complete and locked

    def remove(self) -> None:
        self.path.unlink(missing_ok=True)
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)


def _live_tags(folder: Path) -> list[Turn]:
    """Tags whose job is still alive. Leftovers from dead jobs are deleted."""
    live = []
    for path in folder.glob("[!.]*"):
        try:
            with open(path, "rb") as f:
                if _try_flock(f.fileno(), fcntl.LOCK_SH):
                    path.unlink(missing_ok=True)
                    continue
                live.append(Turn(**json.loads(f.read())))
        except (OSError, ValueError, TypeError):
            continue
    return sorted(live, key=lambda t: t.since)


def _log(base: Path, label: str, exclusive: bool, waited: float, held: float, result: str) -> None:
    path = base / "turns.log"
    mode = "exclusive" if exclusive else "shared"
    line = (f"{datetime.now():%Y-%m-%d %H:%M:%S} | {os.getpid()} | {label or '-'} | "
            f"{mode} | {waited:.1f} | {held:.1f} | {result}\n")
    try:
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            path.replace(base / "turns.log.1")
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass                              # logging must never break a job


@contextmanager
def turn(exclusive: bool = False, wait: float = 900, label: str = "",
         directory: str | os.PathLike | None = None):
    """Hold a turn for the duration of the block.

    ``exclusive=True`` runs alone. Otherwise the turn is shared with other shared jobs.
    Raises ``TurnTimeout`` if no turn is free within ``wait`` seconds (0 = try once).

    Yields the file descriptors that keep the turn. Pass them to a child process
    (``pass_fds``) if the turn should survive this process being killed.
    """
    base = _directory(directory)
    waiting, running = base / "waiting", base / "running"
    for folder in (base, waiting, running):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    label = " ".join(label.split()).replace("|", "/")

    start = time.monotonic()
    lock_fd = os.open(base / "lock", os.O_WRONLY | os.O_CREAT, 0o600)
    running_tag = None
    try:
        waiting_tag = _Tag(waiting, label, exclusive)
        try:
            while True:
                # Shared jobs do not start while an exclusive job is waiting.
                blocked = not exclusive and any(t.exclusive for t in _live_tags(waiting))
                if not blocked and _try_flock(lock_fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH):
                    break
                if time.monotonic() - start >= wait:
                    _log(base, label, exclusive, time.monotonic() - start, 0, "timeout")
                    raise TurnTimeout(f"no turn free within {wait:g}s")
                time.sleep(POLL_SECONDS)
            running_tag = _Tag(running, label, exclusive)
        finally:
            waiting_tag.remove()

        waited = time.monotonic() - start
        held_from = time.monotonic()
        result = "error"
        try:
            yield (lock_fd, running_tag.fd)
            result = "ok"
        finally:
            _log(base, label, exclusive, waited, time.monotonic() - held_from, result)
    finally:
        if running_tag:
            running_tag.remove()
        fcntl.flock(lock_fd, fcntl.LOCK_UN)   # also releases copies inherited by children
        os.close(lock_fd)


def status(directory: str | os.PathLike | None = None) -> Status:
    """Who holds a turn and who is waiting."""
    base = _directory(directory)
    return Status(running=_live_tags(base / "running"), waiting=_live_tags(base / "waiting"))
