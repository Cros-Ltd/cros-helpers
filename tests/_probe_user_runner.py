"""Probe for test_runs_without_service_manager.

Runs INSIDE dbus-run-session with a sandbox PATH: starts
`cros-helpers-run --user`, waits up to 5s for org.cros.Power on the
session bus, then stops the runner. Exit 0 only when the name appears.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
TIMEOUT = 5.0


def main() -> int:
    for banned in ("systemctl", "dinitctl", "sv"):
        if shutil.which(banned) is not None:
            print(f"service manager leaked into PATH: {banned}", file=sys.stderr)
            return 1
    import dbus

    runner = subprocess.Popen(
        [os.path.join(ROOT, "bin", "cros-helpers-run"), "--user"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        bus = dbus.SessionBus()
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            if bus.name_has_owner("org.cros.Power"):
                print("org.cros.Power owned")
                return 0
            time.sleep(0.2)
        print("TIMEOUT waiting for org.cros.Power", file=sys.stderr)
        return 1
    finally:
        runner.terminate()
        try:
            runner.wait(timeout=10)
        except subprocess.TimeoutExpired:
            runner.kill()
            runner.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
