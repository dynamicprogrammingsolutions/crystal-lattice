#!/usr/bin/env python3
"""A server to see: a Crystal Lattice server of the account, through the bridge.

    python3 bridge-elixir/deploy/tests/local_sign_in_env.py up
    python3 bridge-elixir/deploy/tests/local_sign_in_server.py start
    python3 bridge-elixir/deploy/tests/local_sign_in_server.py status
    python3 bridge-elixir/deploy/tests/local_sign_in_server.py stop

The server runs from this repository in a scratch workspace of its own, with
the bridge-auth plugin and nothing else, so its login is kept away from any
other project's. It is logged in as the environment's test user through the
plugin's device login, which is approved in a headless browser: no terminal
and no system browser take part.

It needs the packages of the platform's browser helper: ``playwright`` with
its Chromium, and ``requests``. The server itself runs with the interpreter of
this repository's environment (``.venv``), whichever interpreter runs this
script.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import authentik_browser  # the platform's helper for the real login page
import local_sign_in_env as environment  # noqa: E402 - the settings of the environment

SERVER_PORT = 9500
START_TIMEOUT_SECONDS = 240.0
LOGIN_TIMEOUT_SECONDS = 180.0
PLUGIN = "bridge_auth"
WORKSPACE = environment.STATE_DIR / "server"
SERVER_LOG = environment.STATE_DIR / "server.log"
SERVER_PID = environment.STATE_DIR / "server.pid"


def config(env: dict[str, str]) -> dict[str, object]:
    """The smallest configuration that has the plugin, and one agent.

    The agent sits on the echo provider that ships with the core for tests,
    so that a session can be created on this server: the suite of the Web app
    creates one from the page, a write through the bridge. The plugin takes
    the bridge's address from the configuration."""
    return {
        "plugins": [
            "path:${env:BUILTIN_PLUGINS}/bridge-auth-app",
            "plugins.echo_openai_like_provider.EchoOpenAILikeProvider",
        ],
        "providers": {
            "echo_default": {"provider": "echo_openai_like", "model": "echo-fallback"}
        },
        "agents": {"default": {"provider": "echo_default"}},
        "application": {
            "bridge_url": f"ws://localhost:{env['SIGN_IN_BRIDGE_PORT']}/ws/websocket"
        },
    }


def say(message: str) -> None:
    print(message, flush=True)


def server_url(env: dict[str, str]) -> str:
    return f"http://127.0.0.1:{env.get('SIGN_IN_SERVER_PORT', str(SERVER_PORT))}"


def running() -> bool:
    if not SERVER_PID.is_file():
        return False
    try:
        os.kill(int(SERVER_PID.read_text().strip()), 0)
    except ProcessLookupError:
        return False
    return True


def healthy(env: dict[str, str]) -> bool:
    with urllib.request.urlopen(server_url(env) + "/api/health", timeout=3) as response:
        return response.status == 200


def action(
    env: dict[str, str],
    action_id: str,
    inputs: dict[str, Any] | None = None,
    *,
    must_succeed: bool = True,
) -> dict[str, Any]:
    """Run one of the plugin's actions over the server's own API."""
    request = urllib.request.Request(
        server_url(env) + "/actions",
        method="POST",
        data=json.dumps(
            {"plugin": PLUGIN, "action_id": action_id, "inputs": inputs or {}}
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        envelope = json.loads(response.read().decode("utf-8"))
    if envelope.get("status") != "ok" and must_succeed:
        raise SystemExit(
            f"The action “{action_id}” failed: {json.dumps(envelope)[:600]}"
        )
    result = envelope.get("result")
    return result if isinstance(result, dict) else envelope


def wait_until(what: str, probe: Any, timeout: float, interval: float = 1.0) -> None:
    say(f"Waiting for {what} (up to {int(timeout)} s)…")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if probe():
                return
        except (urllib.error.URLError, OSError, ValueError, KeyError):
            pass
        time.sleep(interval)
    raise SystemExit(f"{what} did not happen; see {SERVER_LOG}")


def interpreter() -> str:
    """The interpreter of this repository's environment, for the server."""
    candidate = environment.REPO / ".venv" / "bin" / "python"
    return str(candidate) if candidate.is_file() else sys.executable


def start(env: dict[str, str]) -> None:
    if running():
        say("The server is already running.")
    else:
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        (WORKSPACE / ".crystal").mkdir(exist_ok=True)
        (WORKSPACE / ".crystal" / "config.json").write_text(
            json.dumps(config(env), indent=2) + "\n", encoding="utf-8"
        )
        repo = environment.REPO
        process_env = {
            **os.environ,
            "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": os.pathsep.join(
                [
                    str(repo / "core" / "python"),
                    str(repo / "application" / "python"),
                ]
            ),
        }
        bridge = f"ws://localhost:{env['SIGN_IN_BRIDGE_PORT']}/ws/websocket"
        port = env.get("SIGN_IN_SERVER_PORT", str(SERVER_PORT))
        say(f"Starting a server for the account on {server_url(env)}…")
        with SERVER_LOG.open("a", encoding="utf-8") as log:
            process = subprocess.Popen(
                [
                    interpreter(),
                    "-m",
                    "agent_terminal_app",
                    "--server",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    port,
                    "--config",
                    str(WORKSPACE / ".crystal" / "config.json"),
                    "--enable-bridge",
                    "--bridge-url",
                    bridge,
                    "--bridge-local-http-base",
                    server_url(env),
                    "--bridge-display-name",
                    "Local sign-in test server",
                ],
                cwd=str(WORKSPACE),
                env=process_env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        SERVER_PID.write_text(f"{process.pid}\n")
    wait_until("the server", lambda: healthy(env), START_TIMEOUT_SECONDS)

    # A saved login is only as good as the provider that issued it: the
    # environment's database may have been made anew since. A refresh asks.
    status = action(env, "check_status").get("auth_status") or {}
    if status.get("state") == "authenticated":
        renewed = action(env, "refresh", must_succeed=False)
        renewed_status = renewed.get("auth_status") or {}
        if (
            renewed.get("status") == "ok"
            and renewed_status.get("state") == "authenticated"
        ):
            say(
                "The server is already logged in to the bridge, and the provider still knows it."
            )
            return
        say("The saved login does not hold at this provider; signing in again.")
        action(env, "logout", must_succeed=False)

    attempt = action(env, "login_start").get("auth_status") or {}
    address = attempt.get("verification_url")
    if not address:
        raise SystemExit(f"The login did not start: {attempt}")
    say(f"Approving the device login in a browser, as “{env['SIGN_IN_TEST_USER']}”…")
    if attempt.get("requires_user_code"):
        say(f"The provider asks for the code {attempt.get('user_code')}.")

    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US")
        page.goto(address)
        page.locator("ak-stage-identification").wait_for(
            state="visible", timeout=60_000
        )
        authentik_browser.sign_in(
            page, env["SIGN_IN_TEST_USER"], env["SIGN_IN_TEST_PASSWORD"]
        )
        consent = page.locator("ak-stage-consent")
        try:
            consent.wait_for(state="visible", timeout=30_000)
        except Exception:
            say("The provider did not ask to confirm the device.")
        else:
            authentik_browser.approve_consent(page, device=True)
            say("The device login was confirmed.")
            # The provider stays on its flow address to say so; the stage leaving is the sign.
            try:
                consent.wait_for(state="detached", timeout=30_000)
            except Exception:
                pass
        page.wait_for_timeout(1_500)
        browser.close()

    def authenticated() -> bool:
        state = (
            action(env, "check_status", {"login_id": attempt.get("login_id")}).get(
                "auth_status"
            )
            or {}
        ).get("state")
        if state in {"error", "denied", "expired"}:
            raise SystemExit(f"The login ended as “{state}”; see {SERVER_LOG}")
        return state == "authenticated"

    wait_until("the server to be logged in", authenticated, LOGIN_TIMEOUT_SECONDS)
    say("The server is logged in and registers with the bridge.")


def stop() -> None:
    if not running():
        say("The server is not running.")
        SERVER_PID.unlink(missing_ok=True)
        return
    pid = int(SERVER_PID.read_text().strip())
    say(f"Stopping the server (process group {pid})…")
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.25)
    else:
        # The last resort. A group that is gone, or no longer ours to signal,
        # is left alone: a server is of no use to anyone half alive.
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    SERVER_PID.unlink(missing_ok=True)


def status(env: dict[str, str]) -> None:
    if not running():
        say("The server is not running.")
        return
    say(
        f"The server answers at {server_url(env)}: {action(env, 'check_status').get('auth_status')}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("start", help="start the server and log it in as the test user")
    actions.add_parser("status", help="show the server's bridge login")
    actions.add_parser("stop", help="stop the server")
    args = parser.parse_args()

    env = environment.ensure_env()
    if args.action == "start":
        start(env)
    elif args.action == "status":
        status(env)
    elif args.action == "stop":
        stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
