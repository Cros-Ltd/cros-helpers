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
        # Upstream ReadAll takes namespaces (as) and returns per-namespace
        # dicts (a{sa{sv}}); the frontend calls it at startup. Signatures
        # are explicit: the call must reach the daemon as the frontend
        # sends it, not as our introspection declares it.
        read_all = settings.get_dbus_method("ReadAll")
        got = dict(read_all(["org.freedesktop.appearance"], signature="as"))
        assert set(got) == {"org.freedesktop.appearance"}, got
        ns = dict(got["org.freedesktop.appearance"])
        assert set(ns) == {"color-scheme", "accent-color", "contrast"}, ns
        assert int(ns["color-scheme"]) == 1
        assert str(ns["accent-color"]) == "red"
        assert "org.freedesktop.appearance" in dict(read_all([], signature="as"))
        assert dict(read_all(["org.example.nope"], signature="as")) == {}
        # Malformed input must not kill the daemon (libdbus aborts on a
        # basic-type read of an array).
        read = settings.get_dbus_method("Read")
        assert str(read(dbus.Array(["x"], signature="s"), "color-scheme",
                        signature="ass")) == ""
        assert int(settings.Read("org.freedesktop.appearance",
                                 "color-scheme")) == 1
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
