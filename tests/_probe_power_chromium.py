"""Probe: org.chromium.PowerManager answers on a private bus.

Safe methods only: nothing here suspends, reboots, or changes the
machine's brightness. Setters are covered by unit tests against fake
sysfs, not against the live machine.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
POWERD = os.path.join(ROOT, "power", "cros-powerd")


def load_powerd():
    loader = importlib.machinery.SourceFileLoader("cros_powerd", POWERD)
    spec = importlib.util.spec_from_loader("cros_powerd", loader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    import dbus

    powerd = load_powerd()
    daemon = subprocess.Popen(
        [POWERD,
         "--runtime-state", os.environ["CROS_POWER_RUNTIME_STATE"],
         "--persistent-state", os.environ["CROS_POWER_PERSISTENT_STATE"]],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        bus = dbus.SessionBus()
        deadline = time.time() + 10
        while time.time() < deadline:
            if bus.name_has_owner("org.chromium.PowerManager"):
                break
            time.sleep(0.1)
        else:
            print("TIMEOUT waiting for org.chromium.PowerManager",
                  file=sys.stderr)
            return 1
        proxy = bus.get_object("org.chromium.PowerManager",
                               "/org/chromium/PowerManager")
        api = dbus.Interface(proxy, "org.chromium.PowerManager")

        supply = powerd.proto_decode(bytes(api.GetPowerSupplyProperties()))
        assert 14 in supply and 15 in supply, supply  # external, battery state.

        switches = powerd.proto_decode(bytes(api.GetSwitchStates()))
        assert switches[2] == 2, switches  # TabletMode UNSUPPORTED.
        assert switches[1] in (0, 1, 2), switches  # lid open/closed/absent.

        thermal = powerd.proto_decode(bytes(api.GetThermalState()))
        assert thermal[1] == 1, thermal  # NOMINAL.

        saver = powerd.proto_decode(bytes(api.GetBatterySaverModeState()))
        assert saver[1] in (0, 1), saver

        delays = powerd.proto_decode(bytes(api.GetInactivityDelays()))
        assert delays == {}, delays  # Empty Delays: logind owns idle policy.

        reply = powerd.proto_decode(
            bytes(api.RegisterSuspendDelay(bytearray(b""))))
        assert reply[1] == 1, reply
        dark = powerd.proto_decode(
            bytes(api.RegisterDarkSuspendDelay(bytearray(b""))))
        assert dark[1] == 2, dark

        assert isinstance(bool(api.HasAmbientLightSensor()), bool)
        assert isinstance(bool(api.HasKeyboardBacklight()), bool)
        assert isinstance(bool(api.GetBacklightsForcedOff()), bool)
        assert isinstance(float(api.GetScreenBrightnessPercent()), float)
        assert isinstance(float(api.GetKeyboardBrightnessPercent()), float)

        api.HandleUserActivity(0)  # Must accept and return nothing.
        api.SetPolicy(bytearray(b""))
        api.HandleSuspendReadiness(bytearray(b""))
        api.HandleDarkSuspendReadiness(bytearray(b""))
        api.UnregisterSuspendDelay(bytearray(b""))
        api.RefreshAllPeripheralBattery()

        # dbus-python cannot send unix fds, so CreateArcTimers (sih) is
        # verified through introspection instead of a live call.
        xml = dbus.Interface(proxy,
                             "org.freedesktop.DBus.Introspectable").Introspect()
        assert "CreateArcTimers" in xml, xml
        assert "GetPowerSupplyProperties" in xml, xml
        assert "PowerSupplyPoll" in xml, xml

        try:
            api.GetChargeHistory()
        except dbus.DBusException as exc:
            assert exc.get_dbus_name().endswith(".NotInitialized"), exc
        else:
            raise AssertionError("GetChargeHistory should report uninitialized")

        print("chromium PowerManager OK")
        return 0
    finally:
        daemon.terminate()
        try:
            daemon.wait(timeout=10)
        except subprocess.TimeoutExpired:
            daemon.kill()
            daemon.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
