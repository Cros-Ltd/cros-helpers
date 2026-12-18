# runit services

One directory per daemon, same basenames as the other two managers' units.

## Install

System daemons (the six with a `log/` dir): link into the system service
directory (usually `/var/service`), and create the svlogd target dir the
`log/run` script names (e.g. `/var/log/cros-powerd`), writable by the
service user. The daemons run as the runsvdir's user (root on a system
runsvdir), matching the D-Bus policies, which only let root own the names.

User daemons (`cros-desktop-bridge`, `xdg-desktop-portal-cros`, no `log/`
dir): link into the user service directory (by convention
`~/.local/service` with a user `runsvdir` over it). D-Bus activation
usually starts both before this is needed.

`cros-audio` drives runit user services for pipewire/pipewire-pulse/
wireplumber when `~/.local/service/<daemon>/run` exists and `sv status`
answers for all three (`CROS_RUNIT_USER_SERVICE_DIR` overrides the dir);
otherwise it spawns the daemons directly.

## Verification (Void, `cros-void`, 2026-12-18)

- All 14 `run`/`log/run` scripts pass `sh -n` under dash and shellcheck.
- `runsvdir` + `sv` run in the container: a scratch trivial service and
  the real `power/cros-powerd` (on a private session bus) both report
  `run` via `sv status`, with a stable pid and growing uptime; the
  supervised powerd answers `org.cros.Power.GetState` with live sysfs
  data and degrades honestly without login1 (sleep-inhibitor warning).
- The shipped dirs `exec` installed paths (`/usr/bin/...`,
  `/usr/lib/cros/...`), so live `sv status` of the shipped dirs
  themselves needs an installed tree; paths match the README install
  map instead.
