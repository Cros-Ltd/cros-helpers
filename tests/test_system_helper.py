"""system-helper: package install + login1 power (oneshot CLI)."""
from __future__ import annotations

import os
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "system-helper" / "cros-system-helper"


def run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    merged = dict(os.environ)
    if env:
        merged.update(env)
    return subprocess.run(
        [str(HELPER), *args], capture_output=True, text=True,
        timeout=30, env=merged,
    )


def test_usage_errors(tmp_path):
    assert HELPER.exists(), "system-helper/cros-system-helper is missing"
    assert run().returncode == 2
    assert run("frobnicate").returncode == 2
    assert run("install-package").returncode != 0
    assert run("install-package", "relative.pkg.tar.zst").returncode != 0
    missing = tmp_path / "nope.pkg.tar.zst"
    assert run("install-package", str(missing)).returncode != 0
    wrong_ext = tmp_path / "file.txt"
    wrong_ext.write_text("x")
    assert run("install-package", str(wrong_ext)).returncode != 0


def test_nonroot_refused_by_default(tmp_path):
    pkg = tmp_path / "a.pkg.tar.zst"
    pkg.write_bytes(b"fake")
    proc = run("install-package", str(pkg))
    assert proc.returncode != 0
    assert "root" in proc.stderr.lower() or "pkexec" in proc.stderr.lower()


def make_pkg_tarball(path: Path, members: dict[str, bytes]) -> None:
    with tarfile.open(path, "w:xz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            import io
            tar.addfile(info, io.BytesIO(data))


def test_install_pkg_tarball_into_destdir(tmp_path):
    pkg = tmp_path / "demo-1-1.pkg.tar.xz"
    make_pkg_tarball(pkg, {
        ".PKGINFO": b"pkgname = demo\n",
        "usr/share/cros-test/hello": b"hello\n",
    })
    destdir = tmp_path / "root"
    env = {"CROS_HELPER_ALLOW_NONROOT": "1", "CROS_DESTDIR": str(destdir)}
    proc = run("install-package", str(pkg), env=env)
    assert proc.returncode == 0, proc.stderr
    assert (destdir / "usr/share/cros-test/hello").read_text() == "hello\n"
    assert not (destdir / ".PKGINFO").exists()


def test_install_rejects_path_traversal(tmp_path):
    pkg = tmp_path / "evil-1-1.pkg.tar.xz"
    make_pkg_tarball(pkg, {"../evil": b"x"})
    destdir = tmp_path / "root"
    destdir.mkdir()
    env = {"CROS_HELPER_ALLOW_NONROOT": "1", "CROS_DESTDIR": str(destdir)}
    proc = run("install-package", str(pkg), env=env)
    assert proc.returncode != 0
    assert not (tmp_path / "evil").exists()


def test_install_deb_and_rpm_dispatch(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    for tool in ("dpkg", "rpm"):
        (bindir / tool).write_text(
            "#!/bin/sh\necho \"$@\" > \"${CROS_MOCK_RECORD}.%s\"\n" % tool)
        (bindir / tool).chmod(0o755)
    record = tmp_path / "record"
    env = {"CROS_HELPER_ALLOW_NONROOT": "1",
           "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
           "CROS_MOCK_RECORD": str(record)}
    deb = tmp_path / "demo_1_all.deb"
    deb.write_bytes(b"fake-deb")
    assert run("install-package", str(deb), env=env).returncode == 0
    assert Path(str(record) + ".dpkg").read_text().strip() == f"-i {deb}"
    rpm = tmp_path / "demo-1.noarch.rpm"
    rpm.write_bytes(b"fake-rpm")
    assert run("install-package", str(rpm), env=env).returncode == 0
    assert Path(str(record) + ".rpm").read_text().strip() == f"-i {rpm}"


def test_power_action_calls_login1():
    assert HELPER.exists(), "system-helper/cros-system-helper is missing"
    env = dict(os.environ, CROS_HELPERS_DIR=str(ROOT))
    probe = Path(__file__).with_name("_probe_system_power.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
