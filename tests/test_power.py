"""Power daemon: real sysfs readings and session-bus GetState."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POWERD = ROOT / "power" / "cros-powerd"


def load_powerd():
    assert POWERD.exists(), "power/cros-powerd is missing"
    loader = importlib.machinery.SourceFileLoader("cros_powerd", str(POWERD))
    spec = importlib.util.spec_from_loader("cros_powerd", loader)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_sysfs(root: Path) -> tuple[Path, Path]:
    sys_root = root / "sys"
    proc_root = root / "proc"
    battery = sys_root / "class" / "power_supply" / "BAT0"
    battery.mkdir(parents=True)
    (battery / "type").write_text("Battery\n")
    (battery / "capacity").write_text("42\n")
    (battery / "status").write_text("Discharging\n")
    mains = sys_root / "class" / "power_supply" / "AC0"
    mains.mkdir(parents=True)
    (mains / "type").write_text("Mains\n")
    (mains / "online").write_text("1\n")
    backlight = sys_root / "class" / "backlight" / "panel0"
    backlight.mkdir(parents=True)
    (backlight / "brightness").write_text("30\n")
    (backlight / "max_brightness").write_text("100\n")
    lid = proc_root / "acpi" / "button" / "lid" / "LID0"
    lid.mkdir(parents=True)
    (lid / "state").write_text("state:      open\n")
    return sys_root, proc_root


def test_state_reader_reports_battery_backlight_and_lid(tmp_path):
    powerd = load_powerd()
    sys_root, proc_root = fake_sysfs(tmp_path)
    state = powerd.StateReader(sys_root, proc_root).read()
    assert state["battery_percent"] == 42
    assert state["on_battery"] is False
    assert state["backlight"]["percent"] == 30
    assert state["backlight"]["device"] == "panel0"
    assert state["lid_closed"] is False
    assert {supply["name"] for supply in state["power_supplies"]} == {"BAT0", "AC0"}


def test_once_prints_one_json_sample(tmp_path):
    sys_root, proc_root = fake_sysfs(tmp_path)
    proc = subprocess.run(
        [str(POWERD), "--once",
         "--sys-root", str(sys_root), "--proc-root", str(proc_root)],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    state = json.loads(proc.stdout)
    assert state["battery_percent"] == 42


def test_getstate_on_session_bus(tmp_path):
    assert POWERD.exists(), "power/cros-powerd is missing"
    env = dict(
        os.environ,
        CROS_HELPERS_DIR=str(ROOT),
        CROS_DBUS_BUS="session",
        CROS_POWER_RUNTIME_STATE=str(tmp_path / "power-state.json"),
        CROS_POWER_PERSISTENT_STATE=str(tmp_path / "persistent.json"),
    )
    probe = Path(__file__).with_name("_probe_power.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
