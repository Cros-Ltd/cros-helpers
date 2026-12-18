"""Probe for the portal test: Settings reads the Cros appearance file."""
from __future__ import annotations

import os
import subprocess
import sys
import time

PORTAL = os.environ["CROS_PORTAL"]


def main() -> int:
    import dbus

    os.environ["HOME"] = os.environ["CROS_PROBE_HOME"]
    portal = subprocess.Popen(
        [PORTAL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env=dict(os.environ),
    )
    try:
        bus = dbus.SessionBus()
        name = "org.freedesktop.impl.portal.desktop.cros"
        deadline = time.time() + 5
        while time.time() < deadline:
            if bus.name_has_owner(name):
                break
            time.sleep(0.1)
        else:
            print(f"TIMEOUT waiting for {name}", file=sys.stderr)
            return 1
        settings = dbus.Interface(
            bus.get_object(name, "/org/freedesktop/portal/desktop"),
            "org.freedesktop.impl.portal.Settings")
        assert int(settings.Read("org.freedesktop.appearance", "color-scheme")) == 1
        assert str(settings.Read("org.freedesktop.appearance", "accent-color")) == "red"
        all_settings = dict(settings.ReadAll("org.freedesktop.appearance"))
        assert set(all_settings) == {"color-scheme", "accent-color", "contrast"}
        print("portal settings OK")
        return 0
    finally:
        if portal.poll() is None:
            portal.terminate()
            try:
                portal.wait(timeout=10)
            except subprocess.TimeoutExpired:
                portal.kill()
                portal.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
