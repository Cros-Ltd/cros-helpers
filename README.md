# cros-helpers

Bridges between the Cros Ash shell and the host's real Linux services:
session lifecycle, network (NetworkManager), power, storage/Bluetooth,
accounts (PAM), and the XDG portal backend. No hard dependency on any
init, packager, or distro tool: every daemon also runs as a plain process,
and missing backends degrade to an honest "unavailable".

**Status: alpha.** Frozen Chromium pin `160.0.8177.0`, no automatic
upstream security fixes; see the
[roadmap](https://github.com/Cros-Ltd/cros-docs/blob/main/ROADMAP.md).

- Install: [cros-docs install guides](https://github.com/Cros-Ltd/cros-docs/blob/main/install/sistema-minimo.md)
- Contribute: [CONTRIBUTING.md](CONTRIBUTING.md) ·
  tests: `python3 -m pytest tests -q`

Built on AuraDE (https://github.com/Cam396/aurade) and the neo-lacros
series by Shadichy, both BSD-3-Clause; see `NOTICE`.
