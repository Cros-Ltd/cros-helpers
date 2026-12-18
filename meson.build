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

fs = import('fs')
pam_stack = get_option('pam_stack')
if pam_stack == 'auto'
  # Probe order matters: Void ships both system-auth and system-login,
  # and wants the fuller login stack, like Arch.
  if fs.is_file('/etc/pam.d/common-auth')
    pam_stack = 'common-auth'
  elif fs.is_file('/etc/pam.d/system-login')
    pam_stack = 'system-login'
  elif fs.is_file('/etc/pam.d/system-auth')
    pam_stack = 'system-auth'
  else
    pam_stack = 'system-login'
  endif
endif
install_data('account-helper/pam/cros-@0@.pam'.format(pam_stack),
  install_dir: get_option('sysconfdir') / 'pam.d',
  rename: 'cros')
