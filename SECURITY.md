# Security Policy

## Status

Cros is **alpha** software. The MVP pins Chromium at `160.0.8177.0` with no
automatic upstream security fixes, so treat every release as a snapshot to
re-pin deliberately, not as a continuously patched product.

## Reporting a vulnerability

Please report security issues **privately** through GitHub Security Advisories
for this repository:

<https://github.com/Cros-Ltd/cros-helpers/security/advisories/new>

Do not open a public issue for vulnerabilities. If GitHub private reporting is
unavailable to you, open a public issue containing only a one-line summary
(without details) and ask the maintainers to contact you privately.

Please include: affected version, distro/init, reproduction steps, and impact.
Strip secrets, tokens, passwords, and personal paths from any logs you attach.

## Supported versions

Only the latest alpha release is supported. Fixes land on `main` and ship in
the next tagged alpha; there are no backports to older pins.
