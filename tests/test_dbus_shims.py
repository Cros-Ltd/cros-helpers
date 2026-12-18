"""dbus-shims: spaced + timedate only, real data, honest failures."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_self_test(built_dir):
    proc = subprocess.run(
        [str(built_dir / "cros-dbus-shimd"), "--self-test"],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "spaced" in proc.stdout
    assert "timedate" in proc.stdout
    assert "pipewire-cras" not in proc.stdout
    assert "networkmanager" not in proc.stdout


def test_unknown_service_rejected(built_dir):
    for name in ("networkmanager", "logind", "upower", "pipewire-cras",
                 "udisks2", "bogus"):
        proc = subprocess.run(
            [str(built_dir / "cros-dbus-shimd"), f"--service={name}"],
            capture_output=True, text=True, timeout=30,
        )
        assert proc.returncode != 0, name


def test_spaced_answers_on_session_bus(built_dir):
    root = Path(__file__).resolve().parent.parent
    env = dict(os.environ, CROS_SHIMD=str(built_dir / "cros-dbus-shimd"))
    probe = Path(__file__).with_name("_probe_shimd.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
