"""Session-manager shim: Ash can start a user session (MVP critical #1)."""
from __future__ import annotations

import os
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
    )
    probe = Path(__file__).with_name("_probe_session_shim.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
