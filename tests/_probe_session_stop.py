"""Probe: StopSession terminates the caller, like real session_manager.

Runs INSIDE dbus-run-session with termination enabled (no
CROS_SHIM_STOP_TERMINATES=0): starts the shim, opens a session, then
calls StopSession as its last act. The shim SIGTERMs the caller, so
this process must die by SIGTERM during the sleep below. Prints
SURVIVED and exits 1 if the kill never arrives.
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
        session = dbus.Interface(proxy, IFACE)
        session.StartSession("user@local", "uid-1")
        assert str(session.RetrieveSessionState()) == "started"
        session.StopSession()
        time.sleep(5)
        print("SURVIVED StopSession", file=sys.stderr)
        return 1
    finally:
        shim.terminate()
        try:
            shim.wait(timeout=10)
        except subprocess.TimeoutExpired:
            shim.kill()
            shim.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
