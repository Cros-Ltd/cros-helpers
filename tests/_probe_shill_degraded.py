"""Probe for the shill degrade test: adapter stays up with no NM.

Runs INSIDE dbus-run-session (which has no NetworkManager): starts
cros-shill-nm-adapter, waits for org.chromium.flimflam, checks the
Manager reports idle with no devices, and exits 0 only if the daemon
is still alive afterwards.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
ADAPTER = os.path.join(ROOT, "shill-nm-adapter", "cros-shill-nm-adapter")


def main() -> int:
    import dbus

    adapter = subprocess.Popen(
        [ADAPTER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        bus = dbus.SessionBus()
        deadline = time.time() + 5
        while time.time() < deadline:
            if bus.name_has_owner("org.chromium.flimflam"):
                break
            time.sleep(0.1)
        else:
            print("TIMEOUT waiting for org.chromium.flimflam", file=sys.stderr)
            return 1
        manager = dbus.Interface(
            bus.get_object("org.chromium.flimflam", "/"),
            "org.chromium.flimflam.Manager",
        )
        props = dict(manager.GetProperties())
        assert str(props["State"]) == "idle", props["State"]
        assert list(props["Devices"]) == [], props["Devices"]
        assert list(props["Services"]) == [], props["Services"]
        time.sleep(1)
        assert adapter.poll() is None, "adapter exited without NM"
        print("degraded flimflam OK")
        return 0
    finally:
        if adapter.poll() is None:
            adapter.terminate()
            try:
                adapter.wait(timeout=10)
            except subprocess.TimeoutExpired:
                adapter.kill()
                adapter.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
