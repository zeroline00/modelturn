"""Tests use real processes and real file locks, always in a temporary MODELTURN_DIR."""
import os
import signal
import subprocess
import sys
import time

import pytest

# The child marks that it started, then runs until the release file appears.
HOLD = """
import pathlib, sys, time
pathlib.Path(sys.argv[1]).write_text(str(__import__('os').getpid()))
end = time.time() + 60
while not pathlib.Path(sys.argv[2]).exists() and time.time() < end:
    time.sleep(0.02)
"""


def wait_until(check, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return True
        time.sleep(0.02)
    return False


class Job:
    def __init__(self, tmp, name, mode, env, extra):
        self.started = tmp / f"{name}.started"
        self.release_file = tmp / f"{name}.release"
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "modelturn", "run", f"--{mode}", "--label", name, *extra, "--",
             sys.executable, "-c", HOLD, str(self.started), str(self.release_file)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            start_new_session=True,
        )

    def has_started(self, timeout=10.0):
        return wait_until(self.started.exists, timeout)

    def finish(self):
        self.release_file.write_text("")
        return self.proc.wait(timeout=20)


@pytest.fixture
def turn_dir(tmp_path, monkeypatch):
    directory = tmp_path / "turns"
    monkeypatch.setenv("MODELTURN_DIR", str(directory))
    return directory


@pytest.fixture
def job(tmp_path, turn_dir):
    jobs = []

    def start(name, mode, *extra):
        j = Job(tmp_path, name, mode, dict(os.environ), extra)
        jobs.append(j)
        return j

    yield start
    for j in jobs:
        try:
            os.killpg(j.proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        j.proc.wait(timeout=10)


@pytest.fixture
def cli(turn_dir):
    def call(*args):
        return subprocess.run([sys.executable, "-m", "modelturn", *args],
                              capture_output=True, text=True, timeout=30)

    return call
