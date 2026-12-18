"""Portal backend: appearance settings + self-test, session bus."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def portal_binary(built_dir: Path) -> Path:
    return built_dir / "portal" / "xdg-desktop-portal-cros"


def test_self_test(built_dir):
    proc = subprocess.run(
        [str(portal_binary(built_dir)), "--self-test"],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "self-test: OK" in proc.stdout


def test_settings_read_appearance(built_dir, tmp_path):
    home = tmp_path / "home"
    config = home / ".config" / "cros"
    config.mkdir(parents=True)
    (config / "appearance.json").write_text(json.dumps(
        {"color-scheme": "dark", "accent-color": "red"}))
    env = dict(os.environ,
               CROS_PORTAL=str(portal_binary(built_dir)),
               CROS_PROBE_HOME=str(home))
    probe = Path(__file__).with_name("_probe_portal.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
