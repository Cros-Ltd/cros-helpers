"""cros-session-control tests: lifecycle verbs with a stubbed loginctl.

The stub answers show-session/list-sessions from environment, so status,
lock, sign-out, switch-user and restart run without a live seat. The only
real processes touched are a fake browser (argv0 override) and stub sleepers.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CONTROL = ROOT / "bin" / "cros-session-control"

#: Real host tools the helper needs; loginctl/systemctl are always stubbed.
#: python3 doubles as the fake browser: unlike coreutils sleep it survives
#: an `exec -a` argv0 override (multicall dispatch keys off argv[0]).
REAL_TOOLS = ("id", "sleep", "rm", "mkdir", "cat", "tr", "grep",
              "setsid", "bash", "python3")

LOGINCTL_STUB = """#!/bin/sh
echo "loginctl $*" >> "$STUB_CALL_LOG"
if [ "${1:-}" = "show-session" ]; then
  prop="${3#--property=}"
  if [ "${2:-}" = "${STUB_GREETER_SESSION:-greeter-9}" ]; then
    name="greeter"; tty="${STUB_GREETER_TTY:-tty8}"
  else
    name="cros-user"; tty="tty7"
  fi
  case "$prop" in
    User) echo "${STUB_SESSION_USER:-$(id -u)}" ;;
    Active) echo "yes" ;;
    State) echo "active" ;;
    Type) echo "wayland" ;;
    Seat) echo "${STUB_SEAT:-seat0}" ;;
    LockedHint) echo "no" ;;
    Name) echo "$name" ;;
    TTY) echo "$tty" ;;
  esac
  exit 0
fi
if [ "${1:-}" = "show-user" ]; then
  echo "${STUB_DISPLAY_SESSION:-2}"
  exit 0
fi
if [ "${1:-}" = "list-sessions" ]; then
  printf '%s' "${STUB_SESSION_LIST:-2 1000 cros-user seat0 tty7}"
  if [ -n "${STUB_STATE_DIR:-}" ] && [ -f "$STUB_STATE_DIR/greeter-up" ]; then
    printf '\\n%s 1000 greeter %s %s' \\
      "${STUB_GREETER_SESSION:-greeter-9}" "${STUB_SEAT:-seat0}" \\
      "${STUB_GREETER_TTY:-tty8}"
  fi
  echo
  exit 0
fi
exit 0
"""

SYSTEMCTL_STUB = """#!/bin/sh
echo "systemctl $*" >> "$STUB_CALL_LOG"
if [ "${1:-}" = "cat" ]; then
  exit "${STUB_SYSTEMCTL_CAT_STATUS:-1}"
fi
if [ "${1:-}" = "start" ]; then
  if [ -n "${STUB_STATE_DIR:-}" ]; then
    mkdir -p "$STUB_STATE_DIR" && : >"$STUB_STATE_DIR/greeter-up"
  fi
  exit 0
fi
exit 0
"""


@pytest.fixture()
def ctl_env(tmp_path):
    """Sandboxed PATH with stubbed loginctl; no real managers leak in."""
    sandbox = tmp_path / "sbin"
    sandbox.mkdir()
    for tool in REAL_TOOLS:
        origin = shutil.which(tool)
        assert origin is not None, f"missing test dependency: {tool}"
        (sandbox / tool).symlink_to(origin)
    (sandbox / "loginctl").write_text(LOGINCTL_STUB, encoding="utf-8")
    (sandbox / "loginctl").chmod(0o755)
    state_dir = tmp_path / "stub-state"
    state_dir.mkdir()
    env = {
        "PATH": str(sandbox),
        "HOME": str(tmp_path / "home"),
        "XDG_SESSION_ID": "2",
        "STUB_CALL_LOG": str(tmp_path / "calls.log"),
        "STUB_STATE_DIR": str(state_dir),
    }
    (tmp_path / "home").mkdir()

    def add_systemctl() -> None:
        path = sandbox / "systemctl"
        path.write_text(SYSTEMCTL_STUB, encoding="utf-8")
        path.chmod(0o755)

    def calls() -> str:
        log = Path(env["STUB_CALL_LOG"])
        return log.read_text(encoding="utf-8") if log.exists() else ""

    return {"env": env, "add_systemctl": add_systemctl, "calls": calls,
            "tmp": tmp_path}


def run_ctl(ctl_env, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(CONTROL), *args], env=ctl_env["env"],
        capture_output=True, text=True, timeout=60,
    )


def wait_for_call(ctl_env, needle: str, timeout: float = 10.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        log = ctl_env["calls"]()
        if needle in log:
            return log
        time.sleep(0.1)
    raise AssertionError(f"timed out waiting for {needle!r}\n{ctl_env['calls']()}")


def test_status_reports_session_json(ctl_env):
    proc = run_ctl(ctl_env, "status")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout)
    assert report["session"] == "2"
    assert report["uid"] == os.geteuid()
    assert report["active"] == "yes"
    assert report["state"] == "active"
    assert report["seat"] == "seat0"


def test_status_rejects_foreign_session(ctl_env):
    ctl_env["env"]["STUB_SESSION_USER"] = "424242"
    assert os.geteuid() != 424242
    proc = run_ctl(ctl_env, "status")
    assert proc.returncode == 1
    assert "not owned by this user" in proc.stderr


def test_status_rejects_invalid_session_id(ctl_env):
    ctl_env["env"]["XDG_SESSION_ID"] = ".."
    proc = run_ctl(ctl_env, "status")
    assert proc.returncode == 1
    assert "no valid logind session" in proc.stderr


def test_lock_calls_loginctl(ctl_env):
    proc = run_ctl(ctl_env, "lock")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "loginctl lock-session 2" in ctl_env["calls"]()


def test_sign_out_detached_terminates_session(ctl_env):
    ctl_env["env"]["CROS_SIGN_OUT_DETACHED"] = "1"
    ctl_env["env"]["CROS_BROWSER_ARGV0"] = "/nonexistent/chrome-for-tests"
    proc = run_ctl(ctl_env, "sign-out")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "loginctl terminate-session 2" in ctl_env["calls"]()


def test_sign_out_foreground_detaches_and_returns(ctl_env):
    """The foreground half exits at once; the detached copy terminates."""
    ctl_env["env"]["CROS_BROWSER_ARGV0"] = "/nonexistent/chrome-for-tests"
    proc = run_ctl(ctl_env, "sign-out")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    wait_for_call(ctl_env, "loginctl terminate-session 2")


def test_switch_user_activates_existing_greeter(ctl_env):
    ctl_env["env"]["STUB_SESSION_LIST"] = "2 1000 cros-user seat0 tty7"
    ctl_env["env"]["STUB_STATE_DIR"] = str(ctl_env["tmp"] / "stub-state")
    Path(ctl_env["env"]["STUB_STATE_DIR"], "greeter-up").touch()
    proc = run_ctl(ctl_env, "switch-user")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = ctl_env["calls"]()
    assert "loginctl lock-session 2" in log
    assert "loginctl activate greeter-9" in log


def test_switch_user_without_greeter_fails_honestly(ctl_env):
    """No greeter and no manager unit: a clear error, not a fake switch."""
    assert shutil.which("systemctl", path=ctl_env["env"]["PATH"]) is None
    proc = run_ctl(ctl_env, "switch-user")
    assert proc.returncode == 1
    assert "no greeter session is active" in proc.stderr


def test_switch_user_starts_shipped_greeter_unit(ctl_env):
    """A shipped cros-greetd-vt unit is started, then its session activates."""
    ctl_env["add_systemctl"]()
    ctl_env["env"]["STUB_SYSTEMCTL_CAT_STATUS"] = "0"
    proc = run_ctl(ctl_env, "switch-user")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = ctl_env["calls"]()
    assert "systemctl start cros-greetd-vt@8.service" in log
    assert "loginctl activate greeter-9" in log


def test_restart_terms_browser(ctl_env):
    """restart signals the browser (argv0 override) and reports success."""
    argv0 = "/nonexistent/chrome-for-tests"
    fake = subprocess.Popen(
        ["bash", "-c",
         f"exec -a {argv0} python3 -c 'import time; time.sleep(120)'"],
        env=ctl_env["env"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        ctl_env["env"]["CROS_BROWSER_ARGV0"] = argv0
        ctl_env["env"]["CROS_SIGN_OUT_SCOPE"] = "/"
        proc = run_ctl(ctl_env, "restart")
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert fake.wait(timeout=10) is not None
        assert fake.returncode == -15  # SIGTERM
    finally:
        if fake.poll() is None:
            fake.kill()
            fake.wait(timeout=10)


def test_restart_without_browser_fails_honestly(ctl_env):
    ctl_env["env"]["CROS_BROWSER_ARGV0"] = "/nonexistent/chrome-for-tests"
    ctl_env["env"]["CROS_SIGN_OUT_SCOPE"] = "/"
    proc = run_ctl(ctl_env, "restart")
    assert proc.returncode == 1
    assert "no browser process found" in proc.stderr


def test_unknown_command_exits_2(ctl_env):
    proc = run_ctl(ctl_env, "frobnicate")
    assert proc.returncode == 2
    assert "Usage:" in proc.stderr
