"""Probe for the host-bridge live test (inside dbus-run-session).

Starts cros_host_bridge and cros_desktop_bridge on the session bus:
GetCapabilities must answer with the capability flags, and MimeOpen
must reject a relative target without side effects.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
BRIDGE = os.path.join(ROOT, "host-bridge", "cros_host_bridge.py")
DESKTOP = os.path.join(ROOT, "host-bridge", "cros_desktop_bridge.py")


def wait_for(bus, name: str) -> None:
    deadline = time.time() + 5
    while time.time() < deadline:
        if bus.name_has_owner(name):
            return
        time.sleep(0.1)
    raise SystemExit(f"TIMEOUT waiting for {name}")


def main() -> int:
    import dbus

    children = []
    try:
        children.append(subprocess.Popen(
            [BRIDGE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        children.append(subprocess.Popen(
            [DESKTOP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        bus = dbus.SessionBus()
        wait_for(bus, "org.cros.HostBridge")
        wait_for(bus, "org.cros.DesktopBridge")

        system = dbus.Interface(
            bus.get_object("org.cros.HostBridge", "/org/cros/HostBridge"),
            "org.cros.HostBridge1")
        capabilities = json.loads(str(system.GetCapabilities()))
        assert capabilities["ok"], capabilities
        assert capabilities["operation"] == "capabilities", capabilities
        assert capabilities["data"]["packages"] is False, capabilities

        desktop = dbus.Interface(
            bus.get_object("org.cros.DesktopBridge", "/org/cros/DesktopBridge"),
            "org.cros.DesktopBridge1")
        refused = json.loads(str(desktop.MimeOpen("relative.txt")))
        assert refused["ok"] is False, refused
        assert refused["error"]["code"] == "invalid_argument", refused
        print("host bridge live OK")
        return 0
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
