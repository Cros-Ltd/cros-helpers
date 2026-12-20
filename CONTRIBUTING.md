# Contributing to cros-helpers

`cros-helpers` bridges the Ash shell and the host's real Linux services:
session-manager shim, shill-to-NetworkManager adapter, power, host bridge
(BlueZ/udisks2/desktop open), account helper (PAM), system helper (package
files via pkexec), D-Bus shims (spaced/timedate), and the XDG portal backend.
Every daemon also runs as a plain process (no init dependency), and missing
backends degrade to honest "unavailable", never faked success.

General rules (commit style, DCO, gates, ground rules) are at the bottom of
this file. Product documentation lives in
[cros-docs](https://github.com/Cros-Ltd/cros-docs).

## Set up

```sh
meson setup build
ninja -C build
python3 -m pytest tests -q
```

Requirements: meson, ninja, Python 3 (+dbus, gobject), a C++ toolchain for
the portal/shims, libdbus headers.

## Tests

- `python3 -m pytest tests -q` — Python helper suite (host glibc and musl
  chimera runs should agree).
- `shellcheck` clean on shell scripts.
- Live changes: nested smoke via `cros-nested` (private runtime dir, own
  PipeWire inside the container) — see cros-session's CONTRIBUTING for the
  proven env. `CROS_DBUS_BUS=session|system` (default system) plus the
  shimd `--bus` flag exist for test runs under `dbus-run-session`.

Backend neutrality is a hard rule: no hardcoded distro package manager or
init names in daemon sources; `login1` D-Bus covers logind and elogind
alike, and package-file install accepts tar/dpkg/rpm payloads generically.


## Commit style and DCO

One logical change per commit. Prefix with the area, imperative mood, no
period at the end:

```
session: resolve XDG user dirs, pin stock Files UI
patch: fix shelf matching for X11 windows
void: cros rev _9 (refresh tarball checksum)
docs: add Fedora install guide
```

Sign off every commit with the Developer Certificate of Origin:

```
git commit -s
Signed-off-by: Your Name <you@example.com>
```

Use a real name and an email you control (GitHub noreply addresses are fine).
Unsigned commits will be asked to be resent.

## Brand and attribution gates

Cros keeps upstream attribution visible and product naming clean:

- `cros-docs/tools/brand-gate.sh <path>` must pass for your paths.
- `cros-docs/tools/check-attribution.sh <repo>` must pass: LICENSE stays, and
  NOTICE keeps the AuraDE credit (https://github.com/Cam396/aurade).
- Third-party code keeps its original license and NOTICE entries. BSD-3 code
  may be reused with attribution; GPL code from other projects is read as
  design reference only and must not be copied into Cros (all Cros repos are
  BSD-3-Clause).

## Ground rules (all repos)

- Cros is a Linux desktop for any PC. It does not choose, recommend, or ship
  a browser: links and files open with the distro default app (xdg-open /
  mimeapps, never named in Cros docs or UI).
- There is no app store in Cros, not even a shortcut to the distro store.
- Widevine, proprietary codecs and similar are the distro's job; Cros does
  not embed or download proprietary CDM/codecs.
- Integration with the host system uses generic Linux standards (D-Bus,
  logind/elogind, NetworkManager, PipeWire, PAM `include login`). Distro
  specifics only when unavoidable, documented in cros-docs.
- Session/container tests must use a private runtime dir
  (`cros-nested` default) with their own PipeWire — never touch the host
  `/run/user/1000` audio stack.
- Never commit secrets, tokens, passwords, private IPs, personal hostnames,
  or personal home paths.
- Product language: Cros users are Linux desktop users. "Chromebook" refers
  only to real Chromebook hardware (e.g. a de-Googled Chromebook used as a
  test machine), never to Cros itself or its users.
