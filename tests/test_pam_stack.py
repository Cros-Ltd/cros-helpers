"""PAM stack variants: meson installs the matching /etc/pam.d/cros.

Each case configures a scratch build dir and installs into a DESTDIR, so
no root is needed and the host's /etc is never touched.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

VARIANTS = {
    "system-login": "include   system-login",
    "common-auth": "include   common-auth",
    "system-auth": "include   system-auth",
}


def install_pam(tmp_path: Path, *options: str) -> Path:
    build = tmp_path / "build"
    dest = tmp_path / "dest"
    setup = subprocess.run(
        ["meson", "setup", str(build), str(ROOT),
         "--prefix=/usr", "--sysconfdir=/etc", *options],
        capture_output=True, text=True, timeout=120,
    )
    assert setup.returncode == 0, setup.stdout + setup.stderr
    install = subprocess.run(
        ["meson", "install", "-C", str(build), "--destdir", str(dest)],
        capture_output=True, text=True, timeout=120,
    )
    assert install.returncode == 0, install.stdout + install.stderr
    return dest / "etc" / "pam.d" / "cros"


@pytest.mark.parametrize("stack", sorted(VARIANTS))
def test_explicit_stack_installs_variant(tmp_path, stack):
    pam_file = install_pam(tmp_path, f"-Dpam_stack={stack}")
    assert pam_file.is_file(), f"{stack} variant was not installed"
    assert VARIANTS[stack] in pam_file.read_text(encoding="utf-8")


def test_auto_detects_host_stack(tmp_path):
    """auto follows the same probe order as meson.build on this machine."""
    pam_d = Path("/etc/pam.d")
    if (pam_d / "common-auth").is_file():
        expected = "common-auth"
    elif (pam_d / "system-login").is_file():
        expected = "system-login"
    elif (pam_d / "system-auth").is_file():
        expected = "system-auth"
    else:
        expected = "system-login"
    pam_file = install_pam(tmp_path)
    assert pam_file.is_file(), "auto installed no PAM file"
    assert VARIANTS[expected] in pam_file.read_text(encoding="utf-8")


def test_variants_cover_all_four_facilities():
    """Every variant includes a stack for auth, account, password, session."""
    for stack in VARIANTS:
        text = (ROOT / "account-helper" / "pam" / f"cros-{stack}.pam"
                ).read_text(encoding="utf-8")
        for facility in ("auth", "account", "password", "session"):
            assert facility in text, f"{stack}: missing {facility}"
