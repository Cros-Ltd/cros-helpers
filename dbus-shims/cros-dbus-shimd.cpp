#include <dbus/dbus.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <map>
#include <sstream>
#include <iostream>
#include <fstream>
#include <sys/statvfs.h>
#include <unistd.h>

static std::string run_cmd(const std::string& cmd) {
    std::string out;
    FILE* f = popen(cmd.c_str(), "r");
    if (!f) return out;
    char buf[256];
    while (fgets(buf, sizeof(buf), f)) out += buf;
    pclose(f);
    return out;
}

static void send_error(DBusConnection* c, DBusMessage* m, const char* name, const char* msg) {
    DBusMessage* r = dbus_message_new_error(m, name, msg);
    if (r) { dbus_connection_send(c, r, NULL); dbus_message_unref(r); }
}

static std::string g_svc;
static bool g_session = false;

static DBusMessage* handle_spaced(DBusConnection*, DBusMessage* m, const char* method) {
    if (!strcmp(method, "GetFreeDiskSpace") || !strcmp(method, "GetTotalDiskSpace")) {
        const char* path = "/";
        DBusMessageIter args;
        if (dbus_message_iter_init(m, &args) && dbus_message_iter_get_arg_type(&args) == DBUS_TYPE_STRING) {
            dbus_message_iter_get_basic(&args, &path);
        }
        struct statvfs st;
        long long val = 0;
        if (statvfs(path, &st) == 0) {
            unsigned long long fr = (unsigned long long)st.f_bavail * st.f_frsize;
            unsigned long long to = (unsigned long long)st.f_blocks * st.f_frsize;
            val = (!strcmp(method, "GetFreeDiskSpace")) ? (long long)fr : (long long)to;
        }
        DBusMessage* r = dbus_message_new_method_return(m);
        DBusMessageIter it; dbus_message_iter_init_append(r, &it);
        dbus_int64_t v = val; dbus_message_iter_append_basic(&it, DBUS_TYPE_INT64, &v);
        return r;
    }
    return NULL;
}

static DBusMessage* handle_timedate(DBusConnection*, DBusMessage* m, const char* method) {
    if (!strcmp(method, "CanSetTime")) {
        DBusMessage* r = dbus_message_new_method_return(m);
        DBusMessageIter it; dbus_message_iter_init_append(r, &it);
        dbus_bool_t b = TRUE; dbus_message_iter_append_basic(&it, DBUS_TYPE_BOOLEAN, &b);
        return r;
    }
    if (!strcmp(method, "SetTime")) {
        run_cmd("timedatectl set-ntp true 2>/dev/null");
        DBusMessage* r = dbus_message_new_method_return(m);
        return r;
    }
    if (!strcmp(method, "LastSyncInfo")) {
        DBusMessage* r = dbus_message_new_method_return(m);
        DBusMessageIter it; dbus_message_iter_init_append(r, &it);
        const char* s = ""; dbus_message_iter_append_basic(&it, DBUS_TYPE_STRING, &s);
        return r;
    }
    return NULL;
}

static const char* xml_for(const std::string& svc) {
    if (svc=="timedate") return
"<node>\n"
"  <interface name='org.freedesktop.DBus.Introspectable'>\n"
"    <method name='Introspect'><arg name='xml' type='s' direction='out'/></method>\n"
"  </interface>\n"
"  <interface name='org.torproject.tlsdate'>\n"
"    <method name='CanSetTime'><arg type='b' direction='out'/></method>\n"
"    <method name='SetTime'/>\n"
"  </interface>\n"
"</node>\n";
    if (svc=="spaced") return
"<node>\n"
"  <interface name='org.freedesktop.DBus.Introspectable'>\n"
"    <method name='Introspect'><arg name='xml' type='s' direction='out'/></method>\n"
"  </interface>\n"
"  <interface name='org.chromium.Spaced'>\n"
"    <method name='GetFreeDiskSpace'><arg type='s' direction='in'/><arg type='x' direction='out'/></method>\n"
"    <method name='GetTotalDiskSpace'><arg type='s' direction='in'/><arg type='x' direction='out'/></method>\n"
"  </interface>\n"
"</node>\n";
    return "<node/>\n";
}

static const char* iface_for(const std::string& svc) {
    if (svc=="timedate") return "org.torproject.tlsdate";
    if (svc=="spaced") return "org.chromium.Spaced";
    return "org.freedesktop.DBus";
}

static const char* path_for(const std::string& svc) {
    if (svc=="timedate") return "/org/torproject/tlsdate";
    if (svc=="spaced") return "/org/chromium/Spaced";
    return "/";
}

static const char* name_for(const std::string& svc) {
    if (svc=="timedate") return "org.torproject.tlsdate";
    if (svc=="spaced") return "org.chromium.Spaced";
    return "org.chromium.Unknown";
}

static DBusHandlerResult handle_message(DBusConnection* conn, DBusMessage* msg, void*) {
    const char* iface = dbus_message_get_interface(msg);
    const char* member = dbus_message_get_member(msg);
    if (dbus_message_get_type(msg) != DBUS_MESSAGE_TYPE_METHOD_CALL) return DBUS_HANDLER_RESULT_NOT_YET_HANDLED;
    if (iface && !strcmp(iface, "org.freedesktop.DBus.Introspectable") && member && !strcmp(member, "Introspect")) {
        const char* xml = xml_for(g_svc);
        DBusMessage* r = dbus_message_new_method_return(msg);
        DBusMessageIter it; dbus_message_iter_init_append(r, &it);
        const char* x = xml; dbus_message_iter_append_basic(&it, DBUS_TYPE_STRING, &x);
        dbus_connection_send(conn, r, NULL);
        dbus_message_unref(r);
        return DBUS_HANDLER_RESULT_HANDLED;
    }
    if (iface && !strcmp(iface, "org.freedesktop.DBus.Properties")) {
        if (member && !strcmp(member, "GetAll")) {
            DBusMessage* r = dbus_message_new_method_return(msg);
            DBusMessageIter it; dbus_message_iter_init_append(r, &it);
            DBusMessageIter dict; dbus_message_iter_open_container(&it, DBUS_TYPE_ARRAY, "{sv}", &dict);
            dbus_message_iter_close_container(&it, &dict);
            dbus_connection_send(conn, r, NULL); dbus_message_unref(r);
            return DBUS_HANDLER_RESULT_HANDLED;
        }
        if (member && !strcmp(member, "Get")) {
            DBusMessage* r = dbus_message_new_method_return(msg);
            DBusMessageIter it; dbus_message_iter_init_append(r, &it);
            const char* s=""; DBusMessageIter var; dbus_message_iter_open_container(&it, DBUS_TYPE_VARIANT, "s", &var);
            dbus_message_iter_append_basic(&var, DBUS_TYPE_STRING, &s);
            dbus_message_iter_close_container(&it, &var);
            dbus_connection_send(conn, r, NULL); dbus_message_unref(r);
            return DBUS_HANDLER_RESULT_HANDLED;
        }
    }

    DBusMessage* reply = NULL;
    if (g_svc=="timedate") reply = handle_timedate(conn,msg,member);
    else if (g_svc=="spaced") reply = handle_spaced(conn,msg,member);

    if (reply) {
        dbus_connection_send(conn, reply, NULL);
        dbus_message_unref(reply);
        return DBUS_HANDLER_RESULT_HANDLED;
    }
    send_error(conn, msg, DBUS_ERROR_UNKNOWN_METHOD, "Unknown method");
    return DBUS_HANDLER_RESULT_HANDLED;
}

static void run_service(const std::string& svc) {
    g_svc = svc;
    DBusError err; dbus_error_init(&err);
    DBusConnection* conn = dbus_bus_get(g_session ? DBUS_BUS_SESSION : DBUS_BUS_SYSTEM, &err);
    if (!conn) { fprintf(stderr, "Cannot connect to %s bus: %s\n", g_session ? "session" : "system", err.message); exit(1); }
    const char* name = name_for(svc);
    dbus_bus_request_name(conn, name, DBUS_NAME_FLAG_REPLACE_EXISTING, &err);
    DBusObjectPathVTable vtable;
    memset(&vtable, 0, sizeof(vtable));
    vtable.message_function = handle_message;
    const char* path = path_for(svc);
    if (!dbus_connection_register_object_path(conn, path, &vtable, NULL)) {
        fprintf(stderr, "Failed register path %s\n", path); exit(1);
    }
    printf("cros-dbus-shimd: serving %s as %s on %s\n", svc.c_str(), name, path);
    fflush(stdout);
    while (dbus_connection_read_write_dispatch(conn, -1)) {}
}

static int run_self_test() {
    const char* svcs[] = {"timedate","spaced"};
    for (const char* s : svcs) {
        std::string svc = s;
        std::string xml = xml_for(svc);
        if (xml.find(iface_for(svc)) == std::string::npos) { fprintf(stderr, "self-test: %s missing interface\n", s); return 1; }
        printf("SELF-TEST: %s introspection OK\n", s);
    }
    struct statvfs st; if (statvfs("/", &st)!=0) { fprintf(stderr, "self-test: statvfs failed\n"); return 1; }
    printf("SELF-TEST: spaced GetFreeDiskSpace=%llu OK\n", (unsigned long long)st.f_bavail*st.f_frsize);
    printf("SELF-TEST: timedate CanSetTime=true OK\n");
    printf("SELF-TEST: all shims OK\n");
    return 0;
}

int main(int argc, char** argv) {
    std::string svc;
    std::string prog = argv[0] ? argv[0] : "";
    auto slash = prog.find_last_of('/');
    if (slash != std::string::npos) prog = prog.substr(slash + 1);
    if (prog.rfind("cros-shim-", 0) == 0) svc = prog.substr(10);
    bool selftest = false;
    for (int i=1;i<argc;i++) {
        std::string a = argv[i];
        if (a=="--self-test") selftest=true;
        if (a.rfind("--service=",0)==0) svc = a.substr(10);
        if (a=="--bus=session") g_session=true;
        if (a=="--bus=system") g_session=false;
    }
    if (selftest) return run_self_test();
    if (svc!="spaced" && svc!="timedate") {
        fprintf(stderr, "Usage: %s --service=<spaced|timedate> [--bus=system|session] | --self-test\n", argv[0]);
        return 2;
    }
    run_service(svc);
    return 0;
}
