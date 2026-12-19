"""meson install covers the README install map (no manual copy step).

Configures a scratch build dir and installs into a DESTDIR, so
no root is needed and the host's /usr is never touched.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

EXECUTABLES = [
    "usr/bin/cros-account-helper",
    "usr/bin/cros-dbus-shimd",
    "usr/bin/cros-shill-nm-adapter",
    "usr/bin/cros-hostctl",
    "usr/bin/cros-host-bridge",
    "usr/bin/cros-desktop-bridge",
    "usr/bin/cros-power-status",
    "usr/bin/cros-audio",
    "usr/bin/cros-session-control",
    "usr/bin/cros-system-helper",
    "usr/bin/cros-shim-spaced",
    "usr/bin/cros-shim-timedate",
    "usr/bin/cros-helpers-run",
    "usr/lib/cros-shell/cros-session-manager-shim.py",
    "usr/lib/cros/cros-powerd",
    "usr/lib/cros/cros-power-sleep",
    "usr/lib/cros-host-bridge/cros_host_bridge.py",
    "usr/lib/cros-host-bridge/cros_desktop_bridge.py",
    "usr/lib/cros-host-bridge/cros_hostctl.py",
    "usr/libexec/xdg-desktop-portal-cros",
]

DATA_FILES = [
    "usr/lib/cros-host-bridge/cros_host_bridge_core.py",
    "usr/share/dbus-1/system.d/org.chromium.SessionManager.conf",
    "usr/share/dbus-1/system.d/org.chromium.flimflam.conf",
    "usr/share/dbus-1/system.d/org.chromium.PowerManager.conf",
    "usr/share/dbus-1/system.d/org.cros.Power.conf",
    "usr/share/dbus-1/system.d/org.cros.HostBridge.conf",
    "usr/share/dbus-1/system.d/org.chromium.CrosDbusShims.conf",
    "usr/share/dbus-1/system-services/org.chromium.SessionManager.service",
    "usr/share/dbus-1/system-services/org.cros.HostBridge.service",
    "usr/share/dbus-1/services/org.cros.DesktopBridge.service",
    "usr/share/dbus-1/services/org.freedesktop.impl.portal.desktop.cros.service",
    "usr/share/xdg-desktop-portal/portals/cros.portal",
    "usr/share/polkit-1/actions/org.cros.host-bridge.policy",
    "usr/share/polkit-1/actions/org.cros.system-helper.policy",
    "usr/share/polkit-1/rules.d/49-cros-power.rules",
    "usr/lib/udev/rules.d/60-cros-backlight.rules",
    "usr/lib/tmpfiles.d/cros-power.conf",
    "etc/pam.d/cros",
]

BRIDGE_LINKS = {
    "usr/bin/cros-host-bridge": "cros_host_bridge.py",
    "usr/bin/cros-desktop-bridge": "cros_desktop_bridge.py",
    "usr/bin/cros-hostctl": "cros_hostctl.py",
}


@pytest.fixture(scope="module")
def destdir(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("installmap")
    build = tmp / "build"
    dest = tmp / "dest"
    setup = subprocess.run(
        ["meson", "setup", str(build), str(ROOT),
         "--prefix=/usr", "--sysconfdir=/etc"],
        capture_output=True, text=True, timeout=180,
    )
    assert setup.returncode == 0, setup.stdout + setup.stderr
    compile_ = subprocess.run(
        ["meson", "compile", "-C", str(build)],
        capture_output=True, text=True, timeout=300,
    )
    assert compile_.returncode == 0, compile_.stdout + compile_.stderr
    install = subprocess.run(
        ["meson", "install", "-C", str(build), "--destdir", str(dest)],
        capture_output=True, text=True, timeout=180,
    )
    assert install.returncode == 0, install.stdout + install.stderr
    return dest


def test_install_map_executables(destdir):
    for rel in EXECUTABLES:
        path = destdir / rel
        assert path.exists(), f"meson installed no /{rel}"
        assert os.access(path, os.X_OK), f"/{rel} not executable"


def test_install_map_data_files(destdir):
    for rel in DATA_FILES:
        assert (destdir / rel).is_file(), f"meson installed no /{rel}"


def test_install_map_bridge_links(destdir):
    for link, target in BRIDGE_LINKS.items():
        path = destdir / link
        assert path.is_symlink(), f"/{link} is not a link"
        assert os.readlink(path).endswith(target), os.readlink(path)
        assert path.exists(), f"/{link} dangles"


def test_install_map_no_datadir_portals_conf(destdir):
    # The datadir copy is never read (xdg-desktop-portal only loads
    # <desktop>-portals.conf from XDG_CONFIG_DIRS); cros-session ships the
    # live overlay copy, so helpers must not install a stale twin.
    assert not (destdir / "usr/share/xdg-desktop-portal/cros-portals.conf").exists()


def test_portal_makefile_does_not_install_portals_conf():
    proc = subprocess.run(
        ["make", "-C", str(ROOT / "portal"), "-n", "install"],
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "cros-portals.conf" not in proc.stdout + proc.stderr
    assert "cros.portal" in proc.stdout
