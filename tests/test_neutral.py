"""Neutrality and graceful-degradation tests (plan Task 5, Step 1).

Run inside the nix shell with pytest, dbus-python and PyGObject::

    nix-shell -I nixpkgs=$NIXPKGS -p 'python314.withPackages \
      (ps: [ps.pytest ps.dbus-python ps.pygobject3])' glib dbus \
      --run 'python3 -m pytest tests/test_neutral.py -v'
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_module(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None and spec.loader is not None, f"cannot load {path}"
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_runs_without_service_manager(tmp_path, built_dir):
    """`cros-helpers-run --user` owns org.cros.Power with no init tools."""
    runner = ROOT / "bin" / "cros-helpers-run"
    assert runner.exists(), "bin/cros-helpers-run is missing"
    sandbox = tmp_path / "sbin"
    sandbox.mkdir()
    for tool in ("python3", "dbus-daemon", "dbus-run-session",
                 "sh", "dirname", "mktemp", "sleep"):
        origin = shutil.which(tool)
        assert origin is not None, f"missing test dependency: {tool}"
        (sandbox / tool).symlink_to(origin)
    for banned in ("systemctl", "dinitctl", "sv"):
        assert shutil.which(banned, path=str(sandbox)) is None, banned
    env = dict(os.environ, PATH=str(sandbox), CROS_HELPERS_DIR=str(ROOT))
    probe = Path(__file__).with_name("_probe_user_runner.py")
    proc = subprocess.run(
        [str(sandbox / "dbus-run-session"), "--",
         str(sandbox / "python3"), str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_system_runner_dry_run_lists_daemons():
    """`cros-helpers-run --system --dry-run` resolves every system daemon."""
    runner = ROOT / "bin" / "cros-helpers-run"
    assert runner.exists(), "bin/cros-helpers-run is missing"
    env = dict(os.environ, CROS_HELPERS_DIR=str(ROOT))
    proc = subprocess.run(
        [str(runner), "--system", "--dry-run"],
        env=env, capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for daemon in ("cros-session-manager-shim", "cros-shill-nm-adapter",
                   "cros-powerd", "cros_host_bridge",
                   "cros-dbus-shimd --service=spaced",
                   "cros-dbus-shimd --service=timedate"):
        assert daemon in proc.stdout, daemon


def test_no_networkmanager_degrades():
    """Without NetworkManager the shill adapter reports offline-unmanaged."""
    path = ROOT / "shill-nm-adapter" / "cros-shill-nm-adapter"
    assert path.exists(), "shill-nm-adapter/cros-shill-nm-adapter is missing"
    adapter = load_module("cros_shill_nm_adapter", path)
    assert adapter.adapter_state(nm=None) == "offline-unmanaged"


def test_packages_not_supported():
    """The host bridge answers Packages with NotSupported and no items."""
    path = ROOT / "host-bridge" / "cros_host_bridge_core.py"
    assert path.exists(), "host-bridge/cros_host_bridge_core.py is missing"
    core = load_module("cros_host_bridge_core", path)
    assert core.Packages.Check() == ("NotSupported", [])


#: Daemon sources must not mention a service manager or distro packager.
#: Built by concatenation so this file does not flag itself (as in brand-gate.sh).
BANNED = re.compile("|".join(["system" + "d", "system" + "ctl", "pac" + "man"]),
                     re.IGNORECASE)
#: bin/ launchers whose job is manager selection must name managers to
#: probe them; their neutrality is proven behaviorally instead (each works
#: with no manager on PATH, see test_audio.py / test_session_control.py).
STRING_BAN_EXEMPT = frozenset({
    "bin/cros-audio",
    "bin/cros-session-control",
})
SOURCE_DIRS = (
    "session-manager-shim", "shill-nm-adapter", "power", "host-bridge",
    "account-helper", "system-helper", "dbus-shims", "portal",
    "bin", "systemd", "runit", "dinit",
)
def _source_files():
    for dirname in SOURCE_DIRS:
        root = ROOT / dirname
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file():
                yield path


def test_no_systemd_imports():
    """No service-manager or distro-packager strings in daemon sources."""
    hits = []
    for path in _source_files():
        if str(path.relative_to(ROOT)) in STRING_BAN_EXEMPT:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if BANNED.search(line):
                hits.append(f"{path.relative_to(ROOT)}:{lineno}:{line.strip()}")
    assert not hits, "\n".join(hits)
