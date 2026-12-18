"""Probe for the power test: GetState answers on a private bus."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
POWERD = os.path.join(ROOT, "power", "cros-powerd")


def main() -> int:
    import dbus

    powerd = subprocess.Popen(
        [POWERD,
         "--runtime-state", os.environ["CROS_POWER_RUNTIME_STATE"],
         "--persistent-state", os.environ["CROS_POWER_PERSISTENT_STATE"]],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        bus = dbus.SessionBus()
        deadline = time.time() + 5
        while time.time() < deadline:
            if bus.name_has_owner("org.cros.Power"):
                break
            time.sleep(0.1)
        else:
            print("TIMEOUT waiting for org.cros.Power", file=sys.stderr)
            return 1
        proxy = bus.get_object("org.cros.Power", "/org/cros/Power")
        state = json.loads(str(dbus.Interface(
            proxy, "org.cros.Power").GetState()))
        assert "battery_percent" in state, state
        assert "backlight" in state, state
        print("power GetState OK")
        return 0
    finally:
        powerd.terminate()
        try:
            powerd.wait(timeout=10)
        except subprocess.TimeoutExpired:
            powerd.kill()
            powerd.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
