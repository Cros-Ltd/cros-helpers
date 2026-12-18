"""Probe for the shims test: spaced serves real statvfs on a private bus."""
from __future__ import annotations

import os
import subprocess
import sys
import time

SHIMD = os.environ["CROS_SHIMD"]


def main() -> int:
    import dbus

    shimd = subprocess.Popen(
        [SHIMD, "--service=spaced", "--bus=session"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        bus = dbus.SessionBus()
        deadline = time.time() + 5
        while time.time() < deadline:
            if bus.name_has_owner("org.chromium.Spaced"):
                break
            time.sleep(0.1)
        else:
            print("TIMEOUT waiting for org.chromium.Spaced", file=sys.stderr)
            return 1
        spaced = dbus.Interface(
            bus.get_object("org.chromium.Spaced", "/org/chromium/Spaced"),
            "org.chromium.Spaced")
        free = int(spaced.GetFreeDiskSpace("/"))
        total = int(spaced.GetTotalDiskSpace("/"))
        assert free > 0, free
        assert total >= free, (total, free)
        print(f"spaced OK: free={free} total={total}")
        return 0
    finally:
        if shimd.poll() is None:
            shimd.terminate()
            try:
                shimd.wait(timeout=10)
            except subprocess.TimeoutExpired:
                shimd.kill()
                shimd.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
