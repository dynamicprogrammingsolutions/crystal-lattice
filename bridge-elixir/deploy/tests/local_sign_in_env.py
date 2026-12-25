#!/usr/bin/env python3
"""A local sign-in environment for the bridge: the real flow on one machine.

    python3 bridge-elixir/deploy/tests/local_sign_in_env.py up
    python3 bridge-elixir/deploy/tests/local_sign_in_env.py status
    python3 bridge-elixir/deploy/tests/local_sign_in_env.py down [--keep-data]

The identity provider (Authentik, with its database and worker) runs in
Docker under a Compose project of its own; the bridge runs on the host.
Everything is on ``localhost`` with a port, and every address and secret is a
setting in the environment file this script writes on first use:

    <repository>/.crystal/local-sign-in/env

The values are throwaway and the file is private. Other containers on the
machine are not touched: the project has its own name, its ports are bound to
loopback, and ``down`` removes only its own containers and volume.

Why the bridge runs on the host: it fetches the provider's published settings
at the issuer's own address and insists they name the same issuer. Inside a
container ``localhost`` is the container itself, so only on the host is
``localhost:9000`` the provider.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[3]
COMPOSE_FILE = REPO / "bridge-elixir" / "deploy" / "authentik" / "compose.yml"
BRIDGE_DIR = REPO / "bridge-elixir"
STATE_DIR = REPO / ".crystal" / "local-sign-in"
ENV_FILE = STATE_DIR / "env"
BRIDGE_PID_FILE = STATE_DIR / "bridge.pid"
BRIDGE_LOG = STATE_DIR / "bridge.log"
COMPOSE_LOG = STATE_DIR / "compose.log"

PROJECT = "crystal-lattice-local-sign-in"
PROVIDER_SERVICES = ("postgresql", "authentik-server", "authentik-worker")
#: Folders the Compose file binds; Docker would make them, as the wrong owner.
BIND_DIRS = ("authentik-data", "custom-templates", "certs")

PROVIDER_START_TIMEOUT_SECONDS = 420.0
BRIDGE_START_TIMEOUT_SECONDS = 180.0
GROUP = "bridge-users"
APPLICATION = "crystal-bridge"


def defaults() -> dict[str, str]:
    """The settings of a fresh environment."""
    return {
        "COMPOSE_PROJECT_NAME": PROJECT,
        "COMPOSE_PORT_HTTP": "127.0.0.1:9000",
        "COMPOSE_PORT_HTTPS": "127.0.0.1:9443",
        "PG_USER": "authentik",
        "PG_DB": "authentik",
        "PG_PASS": secrets.token_urlsafe(24),
        "AUTHENTIK_SECRET_KEY": secrets.token_urlsafe(48),
        "AUTHENTIK_BOOTSTRAP_EMAIL": "admin@crystal-lattice.local",
        "AUTHENTIK_BOOTSTRAP_PASSWORD": secrets.token_urlsafe(18),
        "AUTHENTIK_BOOTSTRAP_TOKEN": secrets.token_urlsafe(36),
        "SIGN_IN_PROVIDER_URL": "http://localhost:9000",
        "BRIDGE_OIDC_CLIENT_ID": "crystal-bridge-public",
        "BRIDGE_OIDC_AUDIENCE": "crystal-bridge-public",
        "BRIDGE_OIDC_ISSUER": "http://localhost:9000/application/o/crystal-bridge/",
        # The Compose file needs these even when its bridge service is not started.
        "BRIDGE_PORT": "127.0.0.1:4000",
        "BRIDGE_TOKEN_SECRET": secrets.token_urlsafe(32),
        "BRIDGE_AUTH_MODE": "oidc",
        "BRIDGE_PAIRING_MODE": "disabled",
        "SIGN_IN_BRIDGE_PORT": "4000",
        "SIGN_IN_BRIDGE_TOKEN_SECRET": secrets.token_urlsafe(32),
        "SIGN_IN_WEB_APP_URL": "http://localhost:5173",
        "SIGN_IN_TEST_USER": "local-sign-in",
        "SIGN_IN_TEST_USER_EMAIL": "local-sign-in@crystal-lattice.local",
        "SIGN_IN_TEST_PASSWORD": secrets.token_urlsafe(18),
    }


def issuer_of(env: dict[str, str]) -> str:
    """The issuer as the browser sees it, which is also what the tokens name."""
    return env["BRIDGE_OIDC_ISSUER"]


def bridge_http_base(env: dict[str, str]) -> str:
    return f"http://127.0.0.1:{env['SIGN_IN_BRIDGE_PORT']}"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key] = value
    return env


def write_env(env: dict[str, str]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Private. Written by local_sign_in_env.py: throwaway values of a local environment.",
        "# Every address and secret of the local sign-in environment is a setting here.",
    ]
    lines += [f"{key}={value}" for key, value in env.items()]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ENV_FILE.chmod(0o600)


def ensure_env() -> dict[str, str]:
    if ENV_FILE.is_file():
        env = load_env()
        changed = [key for key, value in defaults().items() if key not in env]
        if changed:
            # A setting the script gained since the file was written.
            fresh = defaults()
            env.update({key: fresh[key] for key in changed})
            write_env(env)
        return env
    env = defaults()
    write_env(env)
    return env


# The environment is this machine alone: a page that talks anywhere else is
# not the build for it, whatever it shows.
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "[::1]"})


def foreign_hosts(hosts: set[str]) -> list[str]:
    """The addresses a page talked to that are not this machine, sorted."""
    return sorted(host for host in hosts if host.rsplit(":", 1)[0] not in LOCAL_HOSTS)


def say(message: str) -> None:
    print(message, flush=True)


def compose(
    env: dict[str, str], *args: str, check: bool = True
) -> subprocess.CompletedProcess[str]:
    command = [
        "docker",
        "compose",
        "-p",
        PROJECT,
        "-f",
        str(COMPOSE_FILE),
        "--env-file",
        str(ENV_FILE),
        *args,
    ]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with COMPOSE_LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n$ {' '.join(command)}\n")
        log.flush()
        result = subprocess.run(
            command, cwd=str(COMPOSE_FILE.parent), text=True, capture_output=True
        )
        log.write(result.stdout)
        log.write(result.stderr)
    if check and result.returncode != 0:
        raise SystemExit(
            f"`{' '.join(args)}` failed with code {result.returncode}; see {COMPOSE_LOG}\n"
            + (result.stderr or result.stdout)[-2000:]
        )
    return result


def get_json(
    url: str, headers: dict[str, str] | None = None, timeout: float = 10.0
) -> Any:
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def call_json(
    method: str, url: str, token: str, body: dict[str, Any] | None = None
) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url,
        method=method,
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        content = response.read().decode("utf-8")
        return json.loads(content) if content else None


def wait_until(
    what: str, probe: Callable[[], bool], timeout: float, interval: float = 3.0
) -> None:
    say(f"Waiting for {what} (up to {int(timeout)} s)…")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if probe():
                return
        except (urllib.error.URLError, OSError, ValueError):
            pass
        time.sleep(interval)
    raise SystemExit(f"{what} did not become ready; see {COMPOSE_LOG} and {BRIDGE_LOG}")


def provider_ready(env: dict[str, str]) -> bool:
    settings = get_json(issuer_of(env) + ".well-known/openid-configuration")
    return settings.get("issuer") == issuer_of(env)


def start_provider(env: dict[str, str]) -> None:
    for name in BIND_DIRS:
        (COMPOSE_FILE.parent / name).mkdir(exist_ok=True)
    say(f"Starting the identity provider under the Compose project “{PROJECT}”…")
    compose(env, "up", "-d", "--no-build", *PROVIDER_SERVICES)
    wait_until(
        "the identity provider, including its blueprints",
        lambda: provider_ready(env),
        PROVIDER_START_TIMEOUT_SECONDS,
    )


def ensure_test_user(env: dict[str, str]) -> None:
    """A user of the ``bridge-users`` group, which the application's policy asks for."""
    base = env["SIGN_IN_PROVIDER_URL"].rstrip("/")
    api = base + "/api/v3"
    token = env["AUTHENTIK_BOOTSTRAP_TOKEN"]
    username = env["SIGN_IN_TEST_USER"]

    def group_pk() -> str | None:
        results = call_json("GET", f"{api}/core/groups/?name={GROUP}", token).get(
            "results", []
        )
        return str(results[0]["pk"]) if results else None

    # The provider answers before it has imported the blueprints.
    wait_until(
        f"the group “{GROUP}” of the blueprints", lambda: group_pk() is not None, 120.0
    )
    assert group_pk() is not None
    group = group_pk()
    assert group is not None
    found = call_json("GET", f"{api}/core/users/?username={username}", token).get(
        "results", []
    )
    if found:
        pk = str(found[0]["pk"])
    else:
        created = call_json(
            "POST",
            f"{api}/core/users/",
            token,
            {
                "username": username,
                "name": "Local sign-in test user",
                "type": "internal",
                "is_active": True,
                "email": env["SIGN_IN_TEST_USER_EMAIL"],
                "path": "users",
                "groups": [group],
            },
        )
        pk = str(created["pk"])
    call_json(
        "POST",
        f"{api}/core/users/{pk}/set_password/",
        token,
        {"password": env["SIGN_IN_TEST_PASSWORD"]},
    )
    call_json(
        "PATCH",
        f"{api}/core/users/{pk}/",
        token,
        {"email": env["SIGN_IN_TEST_USER_EMAIL"]},
    )
    user = call_json("GET", f"{api}/core/users/{pk}/", token)
    if group not in [str(item) for item in user.get("groups", [])]:
        call_json(
            "PATCH",
            f"{api}/core/users/{pk}/",
            token,
            {"groups": [str(item) for item in user.get("groups", [])] + [group]},
        )
    say(f"The test user “{username}” exists and belongs to “{GROUP}”.")


def bridge_environment(env: dict[str, str]) -> dict[str, str]:
    settings = {
        "MIX_ENV": "dev",
        "PORT": env["SIGN_IN_BRIDGE_PORT"],
        "BRIDGE_CLUSTER_STRATEGY": "none",
        "BRIDGE_TOKEN_SECRET": env["SIGN_IN_BRIDGE_TOKEN_SECRET"],
        "BRIDGE_AUTH_MODE": env.get("BRIDGE_AUTH_MODE", "oidc"),
        "BRIDGE_PAIRING_MODE": env.get("BRIDGE_PAIRING_MODE", "disabled"),
        "BRIDGE_OIDC_ISSUER": issuer_of(env),
        "BRIDGE_OIDC_CLIENT_ID": env["BRIDGE_OIDC_CLIENT_ID"],
        "BRIDGE_OIDC_AUDIENCE": env["BRIDGE_OIDC_AUDIENCE"],
    }
    return {**os.environ, **settings}


def bridge_ready(env: dict[str, str]) -> bool:
    with urllib.request.urlopen(
        bridge_http_base(env) + "/health", timeout=3
    ) as response:
        return response.status == 200


def bridge_running() -> bool:
    if not BRIDGE_PID_FILE.is_file():
        return False
    pid = int(BRIDGE_PID_FILE.read_text().strip())
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def start_bridge(env: dict[str, str]) -> None:
    if bridge_running():
        say("The bridge is already running.")
    else:
        if (
            not (BRIDGE_DIR / "_build" / "dev").is_dir()
            or not (BRIDGE_DIR / "deps").is_dir()
        ):
            say(
                "Fetching and compiling the bridge's dependencies; the first time takes a few minutes…"
            )
            for command in (
                ["mix", "local.hex", "--if-missing", "--force"],
                ["mix", "local.rebar", "--if-missing", "--force"],
                ["mix", "deps.get"],
                ["mix", "compile"],
            ):
                with BRIDGE_LOG.open("a", encoding="utf-8") as log:
                    log.write(f"\n$ {' '.join(command)}\n")
                    log.flush()
                    result = subprocess.run(
                        command,
                        cwd=str(BRIDGE_DIR),
                        text=True,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                if result.returncode != 0:
                    raise SystemExit(
                        f"`{' '.join(command)}` failed with code {result.returncode}; see {BRIDGE_LOG}"
                    )
        say("Starting the bridge on the host…")
        with BRIDGE_LOG.open("a", encoding="utf-8") as log:
            process = subprocess.Popen(
                ["mix", "run", "--no-halt"],
                cwd=str(BRIDGE_DIR),
                env=bridge_environment(env),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        BRIDGE_PID_FILE.write_text(f"{process.pid}\n")
    wait_until("the bridge", lambda: bridge_ready(env), BRIDGE_START_TIMEOUT_SECONDS)
    descriptor = get_json(bridge_http_base(env) + "/bridge/v1/authentication")
    mode = descriptor.get("authentication", {}).get("mode")
    if mode != "oidc":
        raise SystemExit(
            f"The bridge reports sign-in mode “{mode}”, not “oidc”; see {BRIDGE_LOG}"
        )
    say("The bridge is up in sign-in mode.")


def stop_bridge() -> None:
    if not bridge_running():
        say("The bridge is not running.")
        BRIDGE_PID_FILE.unlink(missing_ok=True)
        return
    pid = int(BRIDGE_PID_FILE.read_text().strip())
    say(f"Stopping the bridge (process group {pid})…")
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
        # is left alone: the bridge is of no use to anyone half alive.
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    BRIDGE_PID_FILE.unlink(missing_ok=True)


def user_state(env: dict[str, str]) -> dict[str, Any]:
    base = env["SIGN_IN_PROVIDER_URL"].rstrip("/")
    token = env["AUTHENTIK_BOOTSTRAP_TOKEN"]
    found = call_json(
        "GET", f"{base}/api/v3/core/users/?username={env['SIGN_IN_TEST_USER']}", token
    ).get("results", [])
    groups = call_json("GET", f"{base}/api/v3/core/groups/?name={GROUP}", token).get(
        "results", []
    )
    group_pk = str(groups[0]["pk"]) if groups else None
    if not found:
        return {"exists": False}
    user = found[0]
    return {
        "exists": True,
        "active": bool(user.get("is_active")),
        "in_group": (
            group_pk in [str(item) for item in user.get("groups", [])]
            if group_pk
            else False
        ),
    }


def summary(env: dict[str, str]) -> dict[str, Any]:
    provider = None
    try:
        provider = get_json(issuer_of(env) + ".well-known/openid-configuration")
    except (urllib.error.URLError, OSError, ValueError):
        pass
    bridge = None
    try:
        bridge = get_json(bridge_http_base(env) + "/bridge/v1/authentication")
    except (urllib.error.URLError, OSError, ValueError):
        pass
    return {
        "provider": env["SIGN_IN_PROVIDER_URL"] if provider else None,
        "issuer": provider.get("issuer") if provider else None,
        "bridge": (
            f"ws://localhost:{env['SIGN_IN_BRIDGE_PORT']}/ws/websocket"
            if bridge
            else None
        ),
        "bridge_sign_in_mode": (
            bridge.get("authentication", {}).get("mode") if bridge else None
        ),
        "test_user": env["SIGN_IN_TEST_USER"] if provider else None,
        "test_user_state": user_state(env) if provider else None,
        "web_app": env["SIGN_IN_WEB_APP_URL"],
        "sign_in_redirect": env["SIGN_IN_WEB_APP_URL"] + "/sign-in",
    }


def print_summary(env: dict[str, str]) -> None:
    state = summary(env)
    say("")
    say("Local sign-in environment")
    say(f"  Identity provider : {state['provider'] or 'not reachable'}")
    say(f"  Issuer            : {state['issuer'] or '-'}")
    say(
        f"  Bridge            : {state['bridge'] or 'not reachable'}  (sign-in mode {state['bridge_sign_in_mode'] or '-'})"
    )
    say(
        f"  Web app           : {state['web_app']}   sign-in return: {state['sign_in_redirect']}"
    )
    say(
        f"  Test user         : {state['test_user'] or '-'}  {state['test_user_state'] or ''}"
    )
    say(f"  Administrator     : akadmin, password and API token in {ENV_FILE}")
    say(f"  Test password     : {env['SIGN_IN_TEST_PASSWORD']}   (also in {ENV_FILE})")
    say("")
    say("A server to see, in a folder of yours:")
    say(
        f"  crystal-lattice --server --enable-bridge --bridge-url {state['bridge'] or 'ws://localhost:4000/ws/websocket'}"
    )
    say("  crystal-lattice auth login bridge")
    say("")
    say(f"Logs: {COMPOSE_LOG}, {BRIDGE_LOG}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser(
        "up", help="start the identity provider, create the test user, start the bridge"
    )
    actions.add_parser("status", help="show what is reachable")
    down = actions.add_parser(
        "down", help="stop the bridge and remove this environment's containers"
    )
    down.add_argument(
        "--keep-data",
        action="store_true",
        help="keep the provider's database volume between runs",
    )
    args = parser.parse_args()

    env = ensure_env()
    if args.action == "up":
        start_provider(env)
        ensure_test_user(env)
        start_bridge(env)
        print_summary(env)
    elif args.action == "status":
        print_summary(env)
    elif args.action == "down":
        stop_bridge()
        say(f"Removing the Compose project “{PROJECT}”…")
        compose(env, "down", "--remove-orphans", *([] if args.keep_data else ["-v"]))
        say("Stopped. The environment file stays for the next run: " + str(ENV_FILE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
