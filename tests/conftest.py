"""Shared fixtures: build the C/C++ helpers once per session."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BUILD = Path(os.environ.get("CROS_BUILD_DIR", str(ROOT / "build")))


def _run(argv: list[str], **kwargs) -> subprocess.CompletedProcess:
    proc = subprocess.run(argv, capture_output=True, text=True, **kwargs)
    assert proc.returncode == 0, f"{argv}\n{proc.stdout}\n{proc.stderr}"
    return proc


@pytest.fixture(scope="session")
def built_dir() -> Path:
    """Configure (once) and compile every native helper, return build dir."""
    BUILD.mkdir(exist_ok=True)
    if not (BUILD / "build.ninja").exists():
        _run(["meson", "setup", str(BUILD), str(ROOT)])
    _run(["meson", "compile", "-C", str(BUILD)])
    portal_make = ROOT / "portal" / "Makefile"
    if portal_make.exists():
        portal_build = BUILD / "portal"
        portal_build.mkdir(exist_ok=True)
        _run(["make", "-C", str(ROOT / "portal"),
              f"BUILDDIR={portal_build}"])
    return BUILD
