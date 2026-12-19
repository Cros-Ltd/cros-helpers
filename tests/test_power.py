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


# --- org.chromium.PowerManager (what Ash's PowerManagerClient needs) ---

# Every method Ash's PowerManagerClient calls in production (see
# chromeos/dbus/power/power_manager_client.cc), with the exact D-Bus reply
# signature it parses. "empty" means an empty method return.
CHROMIUM_METHODS = {
    "GetPowerSupplyProperties": "ay",
    "GetThermalState": "ay",
    "GetBatterySaverModeState": "ay",
    "GetSwitchStates": "ay",
    "GetChargeHistory": "ay",
    "GetInactivityDelays": "ay",
    "RegisterSuspendDelay": "ay",
    "RegisterDarkSuspendDelay": "ay",
    "HasKeyboardBacklight": "b",
    "GetKeyboardBrightnessPercent": "d",
    "GetScreenBrightnessPercent": "d",
    "HasAmbientLightSensor": "b",
    "GetAmbientLightSensorEnabled": "b",
    "GetKeyboardAmbientLightSensorEnabled": "b",
    "GetBacklightsForcedOff": "b",
    "GetExternalDisplayALSBrightness": "b",
    "CreateArcTimers": "ai",
    "RefreshAllPeripheralBattery": "empty",
    "ChargeNowForAdaptiveCharging": "empty",
    "ToggleKeyboardBacklight": "empty",
    "HandleWakeNotification": "empty",
    "IncreaseScreenBrightness": "empty",
    "DecreaseScreenBrightness": "empty",
    "DecreaseKeyboardBrightness": "empty",
    "IncreaseKeyboardBrightness": "empty",
    "IgnoreNextPowerButtonPress": "empty",
    "RequestRestart": "empty",
    "RequestShutdown": "empty",
    "RequestSuspend": "empty",
    "HandleUserActivity": "empty",
    "HandleVideoActivity": "empty",
    "SetPolicy": "empty",
    "SetIsProjecting": "empty",
    "SetPowerSource": "empty",
    "SetBacklightsForcedOff": "empty",
    "SetExternalDisplayALSBrightness": "empty",
    "HandlePowerButtonAcknowledgment": "empty",
    "SetScreenBrightness": "empty",
    "SetKeyboardBrightness": "empty",
    "SetAmbientLightSensorEnabled": "empty",
    "SetKeyboardAmbientLightSensorEnabled": "empty",
    "SetBatterySaverModeState": "empty",
    "UnregisterSuspendDelay": "empty",
    "UnregisterDarkSuspendDelay": "empty",
    "HandleSuspendReadiness": "empty",
    "HandleDarkSuspendReadiness": "empty",
    "RecordDarkResumeWakeReason": "empty",
    "StartArcTimer": "empty",
    "DeleteArcTimers": "empty",
}


def test_proto_codec_round_trip_with_wire_oracle():
    powerd = load_powerd()
    # Hand-computed protobuf wire bytes (fields in ascending order):
    #   field 7 (double) = 42.0, field 14 (varint) = 0, field 15 (varint) = 1.
    expected = bytes.fromhex("39" "0000000000004540" "70" "00" "78" "01")
    assert powerd.proto_encode({7: 42.0, 14: 0, 15: 1}) == expected
    assert powerd.proto_decode(expected) == {7: 42.0, 14: 0, 15: 1}
    assert powerd.proto_decode(b"") == {}


def test_decode_set_backlight_brightness_request():
    powerd = load_powerd()
    # SetBacklightBrightnessRequest{percent: 50.0}: field 1, double.
    raw = bytes.fromhex("09" "0000000000004940")
    assert powerd.proto_decode(raw) == {1: 50.0}
    assert powerd.request_percent(raw) == 50.0


def test_power_supply_properties_from_sysfs(tmp_path):
    powerd = load_powerd()
    sys_root, proc_root = fake_sysfs(tmp_path)
    state = powerd.StateReader(sys_root, proc_root).read()
    fields = powerd.proto_decode(powerd.build_power_supply_properties(state))
    assert fields[14] == 0  # ExternalPower AC: AC0 is online.
    assert fields[15] == 2  # BatteryState DISCHARGING: kernel says so.
    assert fields[7] == 42.0


def test_power_supply_properties_without_battery(tmp_path):
    powerd = load_powerd()
    sys_root, proc_root = fake_sysfs(tmp_path)
    mains = sys_root / "class" / "power_supply" / "AC0"
    (mains / "online").write_text("1\n")
    import shutil
    shutil.rmtree(sys_root / "class" / "power_supply" / "BAT0")
    state = powerd.StateReader(sys_root, proc_root).read()
    fields = powerd.proto_decode(powerd.build_power_supply_properties(state))
    assert fields[14] == 0  # ExternalPower AC.
    assert fields[15] == 3  # BatteryState NOT_PRESENT.
    assert 7 not in fields  # No battery_percent without a battery.


def test_switch_states_cover_lid_present_and_missing():
    powerd = load_powerd()
    assert powerd.proto_decode(powerd.build_switch_states(False)) == {1: 0, 2: 2}
    assert powerd.proto_decode(powerd.build_switch_states(True)) == {1: 1, 2: 2}
    assert powerd.proto_decode(powerd.build_switch_states(None)) == {1: 2, 2: 2}


def test_thermal_and_battery_saver_protos():
    powerd = load_powerd()
    assert powerd.proto_decode(powerd.build_thermal_event()) == {1: 1}
    assert powerd.proto_decode(powerd.build_battery_saver(False)) == {1: 0}
    assert powerd.proto_decode(powerd.build_battery_saver(True)) == {1: 1}
    assert powerd.proto_decode(powerd.build_suspend_delay_reply(1)) == {1: 1}


def test_suspend_signal_protos():
    powerd = load_powerd()
    imminent = powerd.proto_decode(powerd.build_suspend_imminent(7))
    assert imminent == {1: 7, 2: 2, 3: 0}  # id, reason OTHER, action SUSPEND.
    done = powerd.proto_decode(powerd.build_suspend_done(7))
    assert done[1] == 7


def test_chromium_method_table_covers_every_production_call():
    powerd = load_powerd()
    assert powerd.CHROMIUM_METHOD_OUT == CHROMIUM_METHODS


def test_backlight_read_step_and_write(tmp_path):
    powerd = load_powerd()
    sys_root, proc_root = fake_sysfs(tmp_path)
    backlight = powerd.Backlight(sys_root)
    assert backlight.percent() == 30.0
    backlight.set_percent(50.0)
    assert (sys_root / "class/backlight/panel0/brightness").read_text() == "50\n"
    backlight.step(+10.0)
    assert backlight.percent() == 60.0
    backlight.step(-100.0, allow_off=True)
    assert backlight.percent() == 0.0


def test_chromium_api_on_session_bus(tmp_path):
    assert POWERD.exists(), "power/cros-powerd is missing"
    env = dict(
        os.environ,
        CROS_HELPERS_DIR=str(ROOT),
        CROS_DBUS_BUS="session",
        CROS_POWER_RUNTIME_STATE=str(tmp_path / "power-state.json"),
        CROS_POWER_PERSISTENT_STATE=str(tmp_path / "persistent.json"),
    )
    probe = Path(__file__).with_name("_probe_power_chromium.py")
    proc = subprocess.run(
        ["dbus-run-session", "--", sys.executable, str(probe)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
