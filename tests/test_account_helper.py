"""account-helper: PAM-backed account operations (oneshot CLI)."""
from __future__ import annotations

import getpass
import json
import os
import subprocess
from pathlib import Path


def run(binary: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(binary), *args], input=stdin,
        capture_output=True, text=True, timeout=30,
    )


def test_current_user_json(built_dir):
    proc = run(built_dir / "cros-account-helper", "current-user", "--json")
    assert proc.returncode == 0, proc.stderr
    info = json.loads(proc.stdout)
    assert info["username"] == getpass.getuser()
    assert info["uid"] == os.getuid()
    assert info["home"] == str(Path.home())


def test_usage_errors(built_dir):
    binary = built_dir / "cros-account-helper"
    assert run(binary).returncode == 2
    assert run(binary, "current-user").returncode == 2
    assert run(binary, "verify-password").returncode == 2
    assert run(binary, "frobnicate", "--user", "x").returncode == 2


def test_unknown_user_fails(built_dir):
    proc = run(built_dir / "cros-account-helper",
               "verify-password", "--user", "definitely-not-a-cros-user",
               stdin="wrong\n")
    assert proc.returncode != 0
