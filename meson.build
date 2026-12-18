project('cros-helpers', 'cpp',
  default_options: ['cpp_std=c++17', 'warning_level=2'])

cxx = meson.get_compiler('cpp')
pam = cxx.find_library('pam', required: true)

executable('cros-account-helper',
  'account-helper/cros-account-helper.cc',
  dependencies: [pam],
  install: true)
