# cros-helpers

Bridges between the Cros Ash shell and the host's real Linux services:
session lifecycle, network (NetworkManager), power, storage/Bluetooth,
accounts, and the XDG portal backend. No hard dependency on any init,
packager, or distro tool: every daemon also runs as a plain process
under `cros-helpers-run`, and every backend that is missing degrades
to an honest "unavailable" instead of a faked OK.

General docs live in the `cros-docs` repo (`../cros-docs`).

> Note: the MVP pins Chromium at `160.0.8177.0` with no automatic
> upstream security fixes; see `../cros-docs` for the bump procedure.

## Components

| Directory | Provides | Bus |
|---|---|---|
| `session-manager-shim/` | `org.chromium.SessionManager` (user sessions, lock markers) | system |
| `shill-nm-adapter/` | `org.chromium.flimflam` from NetworkManager (degrades to unmanaged without it) | system |
| `power/` | `org.cros.Power` (sysfs/UPower state, logind sleep hook) | system |
| `host-bridge/` | `org.cros.HostBridge` (BlueZ, udisks2, disk usage) + `org.cros.DesktopBridge` (MIME open) + `cros-hostctl` CLI | system + session |
| `account-helper/` | `cros-account-helper` (PAM verify/change, current-user JSON) | — (oneshot CLI) |
| `system-helper/` | `cros-system-helper` (package-file install, login1 power) via pkexec | — (oneshot CLI) |
| `dbus-shims/` | `org.chromium.Spaced`, `org.torproject.tlsdate` (real statvfs/time answers) | system |
| `portal/` | `org.freedesktop.impl.portal.desktop.cros` (settings, screenshot, screencast, inhibit, wallpaper, shortcuts) | session |

Packages are intentionally unsupported in the MVP: `Packages.Check()`
answers `("NotSupported", [])`, and Files installs package files
through `cros-system-helper` instead of the bridge.

## Install map

`meson install` places every file below, and packagers (see
`cros-packaging`) reuse the same paths, which the renamed `cros-shell`
patches probe or call:

- `/usr/lib/cros-shell/cros-session-manager-shim.py` (probed by Ash)
- `/usr/bin/cros-shill-nm-adapter`, `/usr/bin/cros-hostctl` (called by Files)
- `/usr/bin/cros-host-bridge`, `/usr/bin/cros-desktop-bridge`
- `/usr/lib/cros-host-bridge/cros_host_bridge*.py` (real files behind the links)
- `/usr/lib/cros/cros-powerd`, `/usr/bin/cros-power-status`
- `/usr/bin/cros-audio` (PipeWire stack ensure/status/restart, no manager needed)
- `/usr/bin/cros-session-control` (lock/sign-out/restart/switch-user via logind)
- `/usr/bin/cros-account-helper`, `/etc/pam.d/cros` (one generic file:
  `include login` for all four facilities)
- `/usr/bin/cros-system-helper`
- `/usr/bin/cros-dbus-shimd` (+ `cros-shim-spaced`, `cros-shim-timedate` wrappers)
- `/usr/libexec/xdg-desktop-portal-cros`
- `/usr/bin/cros-helpers-run`

D-Bus policy/activation files ship next to each component (`*.conf`,
`*.service`); polkit actions next to the helpers that need them.
Backlight udev rules, the logind lid snippet, and tmpfiles entries
ship under `power/` with install notes in the Task 5 report.

## Service managers

`systemd/`, `runit/`, and `dinit/` carry one unit per daemon, same
basename in all three (`cros-powerd`, `cros-shill-nm-adapter`, ...).
Session daemons (`xdg-desktop-portal-cros`, `cros-desktop-bridge`)
ship as user units: `systemd/user/`, and runit/dinit user-service
templates with install notes. The portal and both bridges are also
D-Bus activatable, so they start on first use with any init.

Without any of the three, run the daemons as plain processes:

    cros-helpers-run --user      # session scope, no privileges
    cros-helpers-run --system    # system scope, usually as root

`cros-session` supervises the same commands when no manager owns them.

## Tests

Python daemons need `dbus-python` + PyGObject; the C/C++ daemons need
meson, a C++17 compiler, `dbus-1`, and PAM headers; D-Bus tests need
`dbus-run-session`. With nix:

    nix-shell -I nixpkgs=$NIXPKGS -p \
      'python314.withPackages (ps: [ps.pytest ps.dbus-python ps.pygobject3])' \
      glib dbus meson ninja pkg-config gcc gnumake pam shellcheck gnutar xz \
      --run 'python3 -m pytest tests/ -q'

The suite builds the native helpers into `build/` itself (meson for
`cros-account-helper`/`cros-dbus-shimd`, make for the portal) and
drives every daemon on a private bus. `shellcheck bin/*` and the
`cros-docs` `brand-gate.sh`/`check-attribution.sh` gates must be clean.

## Known gaps (MVP follow-ups)

- Sleep hooks for runit/dinit (backlight save/restore) have no
  standard directory; only the hook script ships.
- PAM is one generic file: every facility in `/etc/pam.d/cros` does
  `include login`. On a distro without `/etc/pam.d/login`, the packager
  overrides the install with an equivalent four-line file that includes
  whatever stack that distro uses in its place (its own `login`
  service's includes, or the `common-*`/`system-*` files), keeping the
  service name `cros` so `cros-account-helper` keeps working unchanged.
