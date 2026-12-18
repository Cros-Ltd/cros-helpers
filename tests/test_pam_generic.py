"""Generic PAM file: meson installs one /etc/pam.d/cros for all distros.

Configures a scratch build dir and installs into a DESTDIR, so
no root is needed and the host's /etc is never touched.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "account-helper" / "pam" / "cros.pam"

EXPECTED = (
    "auth     include login\n"
    "account  include login\n"
    "password include login\n"
    "session  include login\n"
)


def install_pam(tmp_path: Path) -> Path:
    build = tmp_path / "build"
    dest = tmp_path / "dest"
    setup = subprocess.run(
        ["meson", "setup", str(build), str(ROOT),
         "--prefix=/usr", "--sysconfdir=/etc"],
        capture_output=True, text=True, timeout=120,
    )
    assert setup.returncode == 0, setup.stdout + setup.stderr
    install = subprocess.run(
        ["meson", "install", "-C", str(build), "--destdir", str(dest)],
        capture_output=True, text=True, timeout=120,
    )
    assert install.returncode == 0, install.stdout + install.stderr
    return dest / "etc" / "pam.d" / "cros"


def test_single_file_installed(tmp_path):
    variants = sorted(p.name for p in (ROOT / "account-helper" / "pam").glob("*.pam"))
    assert variants == ["cros.pam"], f"expected one generic PAM file, got {variants}"
    pam_file = install_pam(tmp_path)
    assert pam_file.is_file(), "meson installed no /etc/pam.d/cros"
    assert pam_file.read_text(encoding="utf-8") == SOURCE.read_text(encoding="utf-8")


def test_contains_only_include_login_lines():
    lines = [ln for ln in SOURCE.read_text(encoding="utf-8").splitlines(keepends=True)
             if ln.strip() and not ln.lstrip().startswith("#")]
    assert "".join(lines) == EXPECTED, "".join(lines)
