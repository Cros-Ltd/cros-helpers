"""Probe for test_session_shim: StartSession round-trip on a private bus.

Runs INSIDE dbus-run-session: starts cros-session-manager-shim, drives
the calls Ash makes at login (StartSession, RetrieveSessionState,
RetrieveActiveSessions, StopSession) and exits 0 only if all answer.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
SHIM = os.path.join(ROOT, "session-manager-shim", "cros-session-manager-shim.py")
IFACE = "org.chromium.SessionManagerInterface"
PATH = "/org/chromium/SessionManager"


def main() -> int:
    import dbus

    shim = subprocess.Popen(
        [SHIM], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        bus = dbus.SessionBus()
        deadline = time.time() + 5
        while time.time() < deadline:
            if bus.name_has_owner("org.chromium.SessionManager"):
                break
            time.sleep(0.1)
        else:
            print("TIMEOUT waiting for org.chromium.SessionManager",
                  file=sys.stderr)
            return 1
        proxy = bus.get_object("org.chromium.SessionManager", PATH)
        shill = dbus.Interface(proxy, IFACE)
        shill.StartSession("user@local", "uid-1")
        state = str(shill.RetrieveSessionState())
        sessions = dict(shill.RetrieveActiveSessions())
        assert state == "started", state
        assert sessions.get("user@local") == "uid-1", sessions
        shill.StopSession()
        assert str(shill.RetrieveSessionState()) == "stopped"
        print("session round-trip OK")
        return 0
    finally:
        shim.terminate()
        try:
            shim.wait(timeout=10)
        except subprocess.TimeoutExpired:
            shim.kill()
            shim.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
