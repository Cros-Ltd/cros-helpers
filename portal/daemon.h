#ifndef XDG_DESKTOP_PORTAL_CROS_DAEMON_H
#define XDG_DESKTOP_PORTAL_CROS_DAEMON_H

#include "portal.h"

namespace cros {

// Exports the portal interfaces on the session bus and serves them until
// SIGTERM/SIGINT.  Returns the process exit code.
int RunDaemon(PortalDaemon* daemon);

}  // namespace cros

#endif  // XDG_DESKTOP_PORTAL_CROS_DAEMON_H
