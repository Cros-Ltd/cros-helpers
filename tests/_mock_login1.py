"""Mock login1 Manager for the system-helper power test.

Owns $CROS_LOGIN1_DEST on the session bus and records the power
method it receives in $CROS_MOCK_RECORD.
"""
from __future__ import annotations

import os

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

DEST = os.environ["CROS_LOGIN1_DEST"]
RECORD = os.environ["CROS_MOCK_RECORD"]


class MockManager(dbus.service.Object):
    @dbus.service.method("org.freedesktop.login1.Manager", in_signature="b")
    def PowerOff(self, interactive):
        with open(RECORD, "w", encoding="utf-8") as handle:
            handle.write(f"PowerOff:{bool(interactive)}")

    @dbus.service.method("org.freedesktop.login1.Manager", in_signature="b")
    def Reboot(self, interactive):
        with open(RECORD, "w", encoding="utf-8") as handle:
            handle.write(f"Reboot:{bool(interactive)}")

    @dbus.service.method("org.freedesktop.login1.Manager", in_signature="b")
    def Suspend(self, interactive):
        with open(RECORD, "w", encoding="utf-8") as handle:
            handle.write(f"Suspend:{bool(interactive)}")


def main() -> int:
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    name = dbus.service.BusName(DEST, bus=bus, do_not_queue=True)
    MockManager(bus, "/org/freedesktop/login1")
    GLib.MainLoop().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
