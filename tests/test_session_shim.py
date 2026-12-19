"""Session-manager shim: Ash can start a user session (MVP critical #1)."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHIM = ROOT / "session-manager-shim" / "cros-session-manager-shim.py"


def test_start_session_roundtrip(tmp_path):
    assert SHIM.exists(), "session-manager-shim/cros-session-manager-shim.py missing"
    env = dict(
        os.environ,
        CROS_HELPERS_DIR=str(ROOT),
        CROS_DBUS_BUS="session",
        CROS_LOCK_STATE_DIR=str(tmp_path / "lock"),
        # The probe asserts state after StopSession, so it must survive it.
        CROS_SHIM_STOP_TERMINATES="0",
    )
    probe = Path(__file__).with_name("_probe_session_shim.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_stop_session_terminates_caller(tmp_path):
    """StopSession SIGTERMs the caller, like real session_manager.

    Without this nothing owns the browser's lifecycle after sign-out:
    chrome waits for a kill that never comes and a Settings restart
    leaves a hung session behind.
    """
    assert SHIM.exists(), "session-manager-shim/cros-session-manager-shim.py missing"
    env = dict(
        os.environ,
        CROS_HELPERS_DIR=str(ROOT),
        CROS_DBUS_BUS="session",
        CROS_LOCK_STATE_DIR=str(tmp_path / "lock"),
    )
    env.pop("CROS_SHIM_STOP_TERMINATES", None)
    probe = Path(__file__).with_name("_probe_session_stop.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    # -15 when the probe is the direct child, 128+15 through dbus-run-session.
    assert proc.returncode in (-signal.SIGTERM, 128 + signal.SIGTERM), \
        proc.stdout + proc.stderr
    assert "SURVIVED" not in proc.stderr
