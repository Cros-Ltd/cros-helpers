"""cros-audio tests: the user PipeWire stack with stubbed binaries.

Every external tool the helper shells out to (service managers, pgrep,
pactl, the daemons themselves) is a stub on a sandbox PATH, so the suite
runs identically on the host and in containers without touching audio.
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "bin" / "cros-audio"
DAEMONS = ("pipewire", "pipewire-pulse", "wireplumber")

#: Real host tools the helper (and stubs) need; everything else is stubbed.
REAL_TOOLS = ("id", "sleep", "rm", "mkdir", "cat", "awk")

PGREP_STUB = """#!/bin/sh
echo "pgrep $*" >> "$STUB_CALL_LOG"
exit "${STUB_PGREP_STATUS:-1}"
"""

PKILL_STUB = """#!/bin/sh
echo "pkill $*" >> "$STUB_CALL_LOG"
exit 0
"""

PACTL_STUB = """#!/bin/sh
echo "pactl $*" >> "$STUB_CALL_LOG"
if [ "$1" = "info" ]; then
  if [ "${STUB_PACTL_READY:-0}" = "1" ]; then
    cat <<'EOF'
Server String: /run/user/1000/pulse/native
Server Name: PulseAudio (on PipeWire 1.2.0)
Default Sink: alsa_output.stub
Default Source: alsa_input.stub
EOF
    exit 0
  fi
  exit 1
fi
exit 0
"""

SYSTEMCTL_STUB = """#!/bin/sh
echo "systemctl $*" >> "$STUB_CALL_LOG"
if [ "${1:-}" = "--user" ] && [ "${2:-}" = "show-environment" ]; then
  if [ "${STUB_SYSTEMCTL_USER_OK:-0}" = "1" ]; then exit 0; else exit 1; fi
fi
if [ "${1:-}" = "--user" ] && [ "${2:-}" = "start" ]; then
  exit "${STUB_SYSTEMCTL_START_STATUS:-0}"
fi
exit 0
"""

DINITCTL_STUB = """#!/bin/sh
echo "dinitctl $*" >> "$STUB_CALL_LOG"
if [ "${1:-}" = "--user" ] && [ "${2:-}" = "list" ]; then
  if [ "${STUB_DINIT_OK:-0}" = "1" ]; then exit 0; else exit 1; fi
fi
exit 0
"""

SV_STUB = """#!/bin/sh
echo "sv $*" >> "$STUB_CALL_LOG"
if [ "${1:-}" = "status" ]; then
  exit "${STUB_SV_STATUS:-1}"
fi
exit 0
"""

DAEMON_STUB = """#!/bin/sh
echo "{name} started" >> "$STUB_CALL_LOG"
exec sleep 60
"""


@pytest.fixture()
def audio_env(tmp_path):
    """Sandboxed HOME + PATH with stubbed audio binaries; kills sleepers."""
    sandbox = tmp_path / "sbin"
    sandbox.mkdir()
    for tool in REAL_TOOLS:
        origin = shutil.which(tool)
        assert origin is not None, f"missing test dependency: {tool}"
        (sandbox / tool).symlink_to(origin)
    home = tmp_path / "home"
    home.mkdir()
    env = {
        "PATH": str(sandbox),
        "HOME": str(home),
        "XDG_STATE_HOME": str(tmp_path / "state"),
        "XDG_RUNTIME_DIR": str(tmp_path / "run"),
        "STUB_CALL_LOG": str(tmp_path / "calls.log"),
        "STUB_PGREP_STATUS": "1",
        "STUB_PACTL_READY": "1",
    }
    (tmp_path / "run").mkdir()

    def add_stub(name: str, body: str) -> None:
        path = sandbox / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)

    def add_daemon_stubs() -> None:
        for name in DAEMONS:
            add_stub(name, DAEMON_STUB.format(name=name))

    def calls() -> str:
        log = Path(env["STUB_CALL_LOG"])
        return log.read_text(encoding="utf-8") if log.exists() else ""

    box = {
        "env": env, "add_stub": add_stub, "add_daemon_stubs": add_daemon_stubs,
        "calls": calls, "tmp": tmp_path,
    }
    yield box
    state = Path(env["XDG_STATE_HOME"]) / "cros" / "audio"
    for pid_file in sorted(state.glob("*.pid")):
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
        except ValueError:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    # Stub sleepers are reaped by init; give them a beat to die.
    time.sleep(0.1)


def run_audio(audio_env, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(AUDIO), *args], env=audio_env["env"],
        capture_output=True, text=True, timeout=60,
    )


def state_pids(audio_env) -> dict[str, int]:
    state = Path(audio_env["env"]["XDG_STATE_HOME"]) / "cros" / "audio"
    pids = {}
    for pid_file in sorted(state.glob("*.pid")):
        pids[pid_file.stem] = int(pid_file.read_text(encoding="utf-8").strip())
    return pids


def test_ensure_direct_spawn_without_managers(audio_env):
    """With no manager on PATH, ensure spawns the daemons and records pids."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_daemon_stubs"]()
    for mgr in ("systemctl", "dinitctl", "sv"):
        assert shutil.which(mgr, path=audio_env["env"]["PATH"]) is None, mgr
    proc = run_audio(audio_env, "ensure")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert set(state_pids(audio_env)) == set(DAEMONS)
    for name in DAEMONS:
        assert f"{name} started" in audio_env["calls"]()


def test_ensure_idempotent_second_run_spawns_nothing(audio_env):
    """A second ensure reuses the recorded pids instead of respawning."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_daemon_stubs"]()
    assert run_audio(audio_env, "ensure").returncode == 0
    first = state_pids(audio_env)
    assert run_audio(audio_env, "ensure").returncode == 0
    assert state_pids(audio_env) == first
    for name in DAEMONS:
        assert audio_env["calls"]().count(f"{name} started") == 1


def test_ensure_uses_systemd_user_first(audio_env):
    """A functional systemd --user owns the stack; nothing is spawned."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_stub"]("systemctl", SYSTEMCTL_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_SYSTEMCTL_USER_OK"] = "1"
    proc = run_audio(audio_env, "ensure")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = audio_env["calls"]()
    for name in DAEMONS:
        assert f"systemctl --user start {name}.service" in log
        assert f"{name} started" not in log
    assert state_pids(audio_env) == {}


def test_ensure_falls_through_when_units_missing(audio_env):
    """Broken manager units fall through to direct spawn, failing honestly."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_stub"]("systemctl", SYSTEMCTL_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_SYSTEMCTL_USER_OK"] = "1"
    audio_env["env"]["STUB_SYSTEMCTL_START_STATUS"] = "1"
    audio_env["env"]["STUB_PACTL_READY"] = "0"
    proc = run_audio(audio_env, "ensure")
    assert proc.returncode == 1  # spawned, but pulse never answered
    log = audio_env["calls"]()
    assert "systemctl --user start pipewire.service" in log
    for name in DAEMONS:
        assert f"{name} started" in log


def test_ensure_uses_dinit_user(audio_env):
    """A functional dinit user instance owns the stack."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_stub"]("dinitctl", DINITCTL_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_DINIT_OK"] = "1"
    proc = run_audio(audio_env, "ensure")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = audio_env["calls"]()
    for name in DAEMONS:
        assert f"dinitctl --user start {name}" in log
        assert f"{name} started" not in log


def test_ensure_uses_runit_user_services(audio_env):
    """Supervised ~/.local/service dirs are started with sv, not spawned."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_stub"]("sv", SV_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_SV_STATUS"] = "0"
    service_dir = Path(audio_env["env"]["HOME"]) / ".local" / "service"
    for name in DAEMONS:
        run = service_dir / name / "run"
        run.parent.mkdir(parents=True)
        run.write_text("#!/bin/sh\nexec /usr/bin/true\n", encoding="utf-8")
        run.chmod(0o755)
    proc = run_audio(audio_env, "ensure")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = audio_env["calls"]()
    for name in DAEMONS:
        assert f"sv start {service_dir}/{name}" in log
        assert f"{name} started" not in log
    assert state_pids(audio_env) == {}


def test_restart_kills_and_respawns_direct(audio_env):
    """restart replaces the recorded direct-spawned daemons."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pkill", PKILL_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_daemon_stubs"]()
    assert run_audio(audio_env, "ensure").returncode == 0
    old = state_pids(audio_env)
    assert len(old) == 3
    proc = run_audio(audio_env, "restart")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    new = state_pids(audio_env)
    assert set(new) == set(DAEMONS)
    assert new != old
    for pid in old.values():
        deadline = time.time() + 5.0
        while time.time() < deadline:
            try:
                os.kill(pid, 0)
            except (ProcessLookupError, PermissionError):
                break
            time.sleep(0.05)
        else:
            pytest.fail(f"old daemon pid {pid} survived restart")
    for name in DAEMONS:
        assert audio_env["calls"]().count(f"{name} started") == 2


def test_restart_stops_via_manager(audio_env):
    """restart stops then starts the stack through the functional manager."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pkill", PKILL_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_stub"]("systemctl", SYSTEMCTL_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_SYSTEMCTL_USER_OK"] = "1"
    proc = run_audio(audio_env, "restart")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = audio_env["calls"]()
    for name in DAEMONS:
        assert f"systemctl --user stop {name}.service" in log
        assert f"systemctl --user start {name}.service" in log
        assert f"{name} started" not in log


def test_status_reports_ready_stack(audio_env):
    """status exits 0 and names the backend, manager and daemons."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_daemon_stubs"]()
    assert run_audio(audio_env, "ensure").returncode == 0
    proc = run_audio(audio_env, "status")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Cros audio backend: PipeWire" in proc.stdout
    assert "Service manager: direct" in proc.stdout
    for name in DAEMONS:
        assert name in proc.stdout
    assert "Pulse server: PulseAudio (on PipeWire 1.2.0)" in proc.stdout
    assert "Default output: alsa_output.stub" in proc.stdout


def test_status_reports_dead_stack(audio_env):
    """status exits 1 when nothing runs and pulse never answers."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_stub"]("pactl", PACTL_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_PACTL_READY"] = "0"
    proc = run_audio(audio_env, "status")
    assert proc.returncode == 1
    assert "not running" in proc.stdout
    assert "Run: cros-audio ensure" in proc.stdout


def test_status_without_pactl_uses_process_state(audio_env):
    """Without pactl, status falls back to per-daemon process state."""
    audio_env["add_stub"]("pgrep", PGREP_STUB)
    audio_env["add_daemon_stubs"]()
    audio_env["env"]["STUB_PGREP_STATUS"] = "0"
    proc = run_audio(audio_env, "status")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "unknown (pactl not found)" in proc.stdout
    audio_env["env"]["STUB_PGREP_STATUS"] = "1"
    proc = run_audio(audio_env, "status")
    assert proc.returncode == 1


def test_unknown_command_exits_2(audio_env):
    proc = run_audio(audio_env, "frobnicate")
    assert proc.returncode == 2
    assert "usage:" in proc.stderr
