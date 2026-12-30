import os
import signal
import sys

import pytest

from modelturn import TurnTimeout, status, turn

from conftest import wait_until


def can_take(exclusive, wait=0.0):
    try:
        with turn(exclusive=exclusive, wait=wait):
            return True
    except TurnTimeout:
        return False


def waiting_labels():
    return [t.label for t in status().waiting]


def test_shared_turns_overlap(job):
    a, b = job("a", "shared"), job("b", "shared")
    assert a.has_started() and b.has_started()


def test_exclusive_blocks_shared_and_exclusive(job):
    a = job("image", "exclusive")
    assert a.has_started()
    assert not can_take(exclusive=False, wait=0.3)
    assert not can_take(exclusive=True, wait=0.3)
    assert a.finish() == 0
    assert can_take(exclusive=False)


def test_shared_blocks_exclusive(job):
    a = job("chat", "shared")
    assert a.has_started()
    assert not can_take(exclusive=True, wait=0.3)


def test_waiting_exclusive_goes_before_new_shared(job):
    first = job("first", "shared")
    assert first.has_started()
    image = job("image", "exclusive")
    assert wait_until(lambda: "image" in waiting_labels())
    late = job("late", "shared")
    assert wait_until(lambda: "late" in waiting_labels())
    assert not late.has_started(timeout=0.5)

    first.finish()
    assert image.has_started()
    assert not late.has_started(timeout=0.5)
    image.finish()
    assert late.has_started()


def test_killed_waiter_stops_blocking(job):
    first = job("first", "shared")
    assert first.has_started()
    image = job("image", "exclusive")
    assert wait_until(lambda: "image" in waiting_labels())
    os.killpg(image.proc.pid, signal.SIGKILL)
    image.proc.wait(timeout=10)
    assert can_take(exclusive=False, wait=2)


def test_killed_job_frees_the_turn(job):
    a = job("image", "exclusive")
    assert a.has_started()
    os.killpg(a.proc.pid, signal.SIGKILL)
    a.proc.wait(timeout=10)
    assert can_take(exclusive=True, wait=5)


def test_turn_is_kept_while_an_orphaned_command_still_runs(job):
    """Killing only the wrapper must not free memory the command is still using."""
    a = job("image", "exclusive")
    assert a.has_started()
    a.proc.kill()
    a.proc.wait(timeout=10)
    assert not can_take(exclusive=True, wait=0.3)
    assert [t.label for t in status().running] == ["image"]
    a.release_file.write_text("")
    assert can_take(exclusive=True, wait=10)


def test_background_grandchild_does_not_keep_the_turn(cli):
    spawn = ("import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(5)'],"
             "close_fds=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)")
    assert cli("run", "--exclusive", "--", sys.executable, "-c", spawn).returncode == 0
    assert can_take(exclusive=True)


def test_released_after_exception(turn_dir):
    with pytest.raises(ValueError):
        with turn(exclusive=True):
            raise ValueError("boom")
    assert can_take(exclusive=True)
    assert status().running == [] and status().waiting == []
