# Build the xdg-desktop-portal-cros daemon and install its files.
#
# Built with plain make + g++ against libdbus-1 (pkg-config flags when
# available, well-known fallbacks otherwise) so it builds offline with only
# the system toolchain installed.

BIN := xdg-desktop-portal-cros

CXX ?= c++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra

DBUS_CFLAGS := $(shell pkg-config --cflags dbus-1 2>/dev/null || echo -I/usr/include/dbus-1.0 -I/usr/lib/dbus-1.0/include)
DBUS_LIBS := $(shell pkg-config --libs dbus-1 2>/dev/null || echo -ldbus-1)

SRCS := portal.cpp daemon.cpp xdg-desktop-portal-cros.cpp
BUILDDIR ?= .
OBJS := $(addprefix $(BUILDDIR)/,$(SRCS:.cpp=.o))
BINPATH := $(BUILDDIR)/$(BIN)

all: $(BINPATH)

$(BINPATH): $(OBJS)
	$(CXX) $(CXXFLAGS) -o $@ $^ $(DBUS_LIBS)

$(BUILDDIR)/%.o: %.cpp portal.h daemon.h
	$(CXX) $(CXXFLAGS) $(DBUS_CFLAGS) -c -o $@ $<

DESTDIR ?=
PREFIX ?= /usr

install: $(BINPATH)
	install -Dm755 $(BINPATH) "$(DESTDIR)$(PREFIX)/libexec/xdg-desktop-portal-cros"
	install -Dm644 cros.portal "$(DESTDIR)$(PREFIX)/share/xdg-desktop-portal/portals/cros.portal"
	install -Dm644 cros-portals.conf "$(DESTDIR)$(PREFIX)/share/xdg-desktop-portal/cros-portals.conf"
	install -Dm644 org.freedesktop.impl.portal.desktop.cros.service "$(DESTDIR)$(PREFIX)/share/dbus-1/services/org.freedesktop.impl.portal.desktop.cros.service"

clean:
	rm -f $(OBJS) $(BINPATH)

.PHONY: all clean install
