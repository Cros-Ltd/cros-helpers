project('cros-helpers', 'cpp',
  default_options: ['cpp_std=c++17', 'warning_level=2'])

cxx = meson.get_compiler('cpp')
pam = cxx.find_library('pam', required: true)
dbus_dep = dependency('dbus-1', required: true)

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
