"""Probe for the system-helper power test (inside dbus-run-session)."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time

ROOT = os.environ["CROS_HELPERS_DIR"]
HELPER = os.path.join(ROOT, "system-helper", "cros-system-helper")
MOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_mock_login1.py")


def main() -> int:
    import dbus

    with tempfile.TemporaryDirectory() as tmp:
        record = os.path.join(tmp, "record")
        env = dict(os.environ, CROS_LOGIN1_DEST="org.test.Login1",
                   CROS_MOCK_RECORD=record)
        mock = subprocess.Popen(
            [sys.executable, MOCK], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            bus = dbus.SessionBus()
            deadline = time.time() + 5
            while time.time() < deadline:
                if bus.name_has_owner("org.test.Login1"):
                    break
                time.sleep(0.1)
            else:
                print("TIMEOUT waiting for mock login1", file=sys.stderr)
                return 1
            for action, method in (("poweroff", "PowerOff"),
                                   ("reboot", "Reboot"),
                                   ("suspend", "Suspend")):
                if os.path.exists(record):
                    os.unlink(record)
                helper_env = dict(env, CROS_DBUS_BUS="session")
                proc = subprocess.run(
                    [HELPER, action], env=helper_env,
                    capture_output=True, text=True, timeout=30,
                )
                assert proc.returncode == 0, proc.stderr
                with open(record, encoding="utf-8") as handle:
                    assert handle.read() == f"{method}:False", method
            print("login1 power calls OK")
            return 0
        finally:
            mock.terminate()
            try:
                mock.wait(timeout=10)
            except subprocess.TimeoutExpired:
                mock.kill()
                mock.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
