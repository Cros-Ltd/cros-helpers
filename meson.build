project('cros-helpers', 'cpp',
  meson_version: '>= 0.61.0',
  default_options: ['cpp_std=c++17', 'warning_level=2'])

cxx = meson.get_compiler('cpp')
pam = cxx.find_library('pam', required: true)
dbus_dep = dependency('dbus-1', required: true)

prefix = get_option('prefix')
datadir = get_option('datadir')
bindir = get_option('bindir')

executable('cros-account-helper',
  'account-helper/cros-account-helper.cc',
  dependencies: [pam],
  install: true)

executable('cros-dbus-shimd',
  'dbus-shims/cros-dbus-shimd.cpp',
  dependencies: [dbus_dep],
  install: true)

install_data('account-helper/pam/cros.pam',
  install_dir: get_option('sysconfdir') / 'pam.d',
  rename: 'cros')

# Portal backend (same sources as portal/Makefile, which stays as the
# offline fallback build).
executable('xdg-desktop-portal-cros',
  'portal/portal.cpp',
  'portal/daemon.cpp',
  'portal/xdg-desktop-portal-cros.cpp',
  dependencies: [dbus_dep],
  install: true,
  install_dir: get_option('libexecdir'))

# Daemons and CLIs (see README.md install map).
install_data('session-manager-shim/cros-session-manager-shim.py',
  install_dir: prefix / 'lib' / 'cros-shell',
  install_mode: 'rwxr-xr-x')
install_data('shill-nm-adapter/cros-shill-nm-adapter',
  install_dir: bindir,
  install_mode: 'rwxr-xr-x')
install_data('power/cros-powerd',
  'power/cros-power-sleep',
  install_dir: prefix / 'lib' / 'cros',
  install_mode: 'rwxr-xr-x')
install_data('power/cros-power-status',
  install_dir: bindir,
  install_mode: 'rwxr-xr-x')
install_data('bin/cros-helpers-run',
  'bin/cros-audio',
  'bin/cros-session-control',
  install_dir: bindir,
  install_mode: 'rwxr-xr-x')
install_data('system-helper/cros-system-helper',
  install_dir: bindir,
  install_mode: 'rwxr-xr-x')
install_data('dbus-shims/cros-shim-spaced',
  'dbus-shims/cros-shim-timedate',
  install_dir: bindir,
  install_mode: 'rwxr-xr-x')

# Host bridge: real files under /usr/lib, entry points linking to them.
install_data('host-bridge/cros_host_bridge.py',
  'host-bridge/cros_desktop_bridge.py',
  'host-bridge/cros_hostctl.py',
  install_dir: prefix / 'lib' / 'cros-host-bridge',
  install_mode: 'rwxr-xr-x')
install_data('host-bridge/cros_host_bridge_core.py',
  install_dir: prefix / 'lib' / 'cros-host-bridge')
install_symlink('cros-host-bridge',
  pointing_to: '../lib/cros-host-bridge/cros_host_bridge.py',
  install_dir: bindir)
install_symlink('cros-desktop-bridge',
  pointing_to: '../lib/cros-host-bridge/cros_desktop_bridge.py',
  install_dir: bindir)
install_symlink('cros-hostctl',
  pointing_to: '../lib/cros-host-bridge/cros_hostctl.py',
  install_dir: bindir)

# D-Bus policy and activation files, next to each component in the tree.
install_data('session-manager-shim/org.chromium.SessionManager.conf',
  'shill-nm-adapter/org.chromium.flimflam.conf',
  'power/org.chromium.PowerManager.conf',
  'power/org.cros.Power.conf',
  'host-bridge/org.cros.HostBridge.conf',
  'dbus-shims/org.chromium.CrosDbusShims.conf',
  install_dir: datadir / 'dbus-1' / 'system.d')
install_data('session-manager-shim/org.chromium.SessionManager.service',
  'host-bridge/org.cros.HostBridge.service',
  install_dir: datadir / 'dbus-1' / 'system-services')
install_data('host-bridge/org.cros.DesktopBridge.service',
  'portal/org.freedesktop.impl.portal.desktop.cros.service',
  install_dir: datadir / 'dbus-1' / 'services')

# Portal backend data. No datadir portals.conf: xdg-desktop-portal only
# loads <desktop>-portals.conf from XDG_CONFIG_DIRS, and cros-session
# ships that live overlay copy.
install_data('portal/cros.portal',
  install_dir: datadir / 'xdg-desktop-portal' / 'portals')

# polkit, udev, tmpfiles.
install_data('host-bridge/org.cros.host-bridge.policy',
  'system-helper/org.cros.system-helper.policy',
  install_dir: datadir / 'polkit-1' / 'actions')
install_data('system-helper/49-cros-power.rules',
  install_dir: datadir / 'polkit-1' / 'rules.d')
install_data('power/60-cros-backlight.rules',
  install_dir: prefix / 'lib' / 'udev' / 'rules.d')
install_data('power/cros-power.tmpfiles',
  install_dir: prefix / 'lib' / 'tmpfiles.d',
  rename: 'cros-power.conf')
