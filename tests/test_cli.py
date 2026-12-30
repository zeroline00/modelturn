import sys

from conftest import wait_until

from modelturn import status


def test_exit_code_passes_through(cli):
    assert cli("run", "--shared", "--", sys.executable, "-c", "raise SystemExit(7)").returncode == 7


def test_missing_command_is_127(cli):
    assert cli("run", "--shared", "--", "definitely-not-a-command").returncode == 127


def test_timeout_is_75_and_command_does_not_run(cli, job, tmp_path):
    a = job("image", "exclusive")
    assert a.has_started()
    marker = tmp_path / "ran"
    result = cli("run", "--shared", "--wait", "0.3", "--",
                 sys.executable, "-c", f"open({str(marker)!r}, 'w')")
    assert result.returncode == 75
    assert not marker.exists()


def test_a_mode_is_required(cli):
    assert cli("run", "--", "true").returncode == 2


def test_status_shows_running_and_waiting(cli, job):
    a = job("image", "exclusive")
    assert a.has_started()
    job("chat", "shared")
    assert wait_until(lambda: [t.label for t in status().waiting] == ["chat"])
    out = cli("status").stdout
    assert "running" in out and "image" in out
    assert "waiting" in out and "chat" in out


def test_log_keeps_the_label_not_the_arguments(cli, turn_dir):
    cli("run", "--shared", "--", sys.executable, "-c", "pass", "--api-key=SECRET123")
    log = (turn_dir / "turns.log").read_text()
    assert "SECRET123" not in log
    assert "ok" in log
