"""The suite of the Web app's own sign-in and bridge connection, on the local environment.

One command. It starts what the flow needs, drives the Web app's page in a
real browser, and stops everything it started, whatever happened:

1. the identity provider in Docker, the test user, and the bridge on the host
   (``local_sign_in_env.py``);
2. a server of the test account (``local_sign_in_server.py``);
3. the Web app, built for this environment's bridge and served statically on
   the address the provider returns to: as a published app is, not as the
   development page is;
4. the flow (``local_sign_in_web_app.py``): sign in, come back, the account,
   the servers, a connection through the bridge, its sessions read, a session
   created, and a sign-in kept over a reload.

With ``--shell electron`` it drives the desktop application instead of the
page, or with ``--shell both``, after the page: the real application, whose
application process owns the sign-in, with the sign-in page opened by a
scripted browser (``local_sign_in_opener.py``) in place of the system one,
and the return received on the application's loopback port.

    npm run integration:bridge:web-sign-in        (in packages/frontend-sdk)
    npm run integration:bridge:web-sign-in -- --shell electron
    python bridge-elixir/deploy/tests/local_sign_in_suite.py [--headed] [--keep] [--no-build] [--shell web|electron|both]

It needs Docker with Compose v2, Elixir and Erlang, Node, and, in the
interpreter that runs it, Playwright with Chromium. It starts nothing where
something else already listens, and removes only what it started.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import local_sign_in_env as environment  # noqa: E402 - the environment's parts
import local_sign_in_server as server  # noqa: E402 - a server of the account
import local_sign_in_web_app as web_app  # noqa: E402 - the flow, in a browser

REPO = environment.REPO
WEB_APP = REPO / "web" / "crystal-lattice-web"
ELECTRON_APP = REPO / "desktop" / "crystal-lattice-desktop-electron"
BUILD_TIMEOUT_SECONDS = 600.0


def say(message: str) -> None:
    print(message, flush=True)


def build_web_app(env: dict[str, str]) -> Path:
    """Builds the Web app for this environment's bridge, as a published app is built."""
    bridge = f"http://localhost:{env['SIGN_IN_BRIDGE_PORT']}"
    say(f"Building the Web app for the bridge at {bridge}…")
    result = subprocess.run(
        ["npm", "run", "--silent", "web:build"],
        cwd=REPO,
        env={**os.environ, "VITE_BRIDGE_URL": bridge},
        capture_output=True,
        text=True,
        timeout=BUILD_TIMEOUT_SECONDS,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout[-2000:] + result.stderr[-2000:])
        raise RuntimeError("The Web app did not build.")
    page = WEB_APP / "dist" / "index.html"
    if not page.is_file():
        raise RuntimeError("The build left no page.")
    return page.parent


class _Page(http.server.SimpleHTTPRequestHandler):
    """Serves the build; any path that is no file is the page, as a host of a single-page app does."""

    def do_GET(self) -> None:  # noqa: N802 - the name is http.server's
        path = urlsplit(self.path).path
        if path != "/":
            candidate = Path(self.directory) / unquote(path).lstrip("/")
            if candidate.is_file():
                super().do_GET()
                return
        body = (Path(self.directory) / "index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(
        self, format: str, *args: object
    ) -> None:  # noqa: A002 - the name is the base's
        return


def serve(build: Path, port: int) -> http.server.ThreadingHTTPServer:
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", port), functools.partial(_Page, directory=str(build))
    )
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def listening(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def drive_electron(env: dict[str, str], *, build: bool) -> int:
    """Drives the desktop application on this environment. Returns its exit code.

    The application is given this environment's bridge, and a command that
    opens the sign-in page in a scripted browser: the tests never open the
    browser of the person running them. The rest is the application's own:
    the sign-in page it opens, the loopback port it listens on, the store it
    keeps the account in, and the channel its page's requests take.
    """
    if build:
        say("Building the desktop application…")
        subprocess.run(
            ["npm", "run", "--silent", "build"], cwd=ELECTRON_APP, check=True
        )
    opener = Path(__file__).resolve().with_name("local_sign_in_opener.py")
    process_env = {
        **os.environ,
        "CRYSTAL_LATTICE_SIGN_IN_BRIDGE_URL": f"ws://localhost:{env['SIGN_IN_BRIDGE_PORT']}/ws/websocket",
        # The interpreter that runs this suite has the browser helper.
        "CRYSTAL_LATTICE_SIGN_IN_OPENER": f"{sys.executable} {opener}",
    }
    result = subprocess.run(
        [
            "npx",
            "vitest",
            "run",
            "--config",
            "vitest.e2e.config.ts",
            "test/e2e/bridge.e2e.test.ts",
        ],
        cwd=ELECTRON_APP,
        env=process_env,
    )
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--headed", action="store_true", help="show the browser window")
    parser.add_argument(
        "--keep",
        action="store_true",
        help="leave the environment, the server, and the page up after the run",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="serve the build as it is, and build nothing",
    )
    parser.add_argument(
        "--shell",
        choices=("web", "electron", "both"),
        default="web",
        help="what to drive: the Web app's page (the default), the desktop application, or both",
    )
    args = parser.parse_args()
    drives_page = args.shell in ("web", "both")

    env = environment.ensure_env()
    ports = {
        "the provider": int(env["COMPOSE_PORT_HTTP"].rsplit(":", 1)[-1]),
        "the bridge": int(env["SIGN_IN_BRIDGE_PORT"]),
        "the server of the account": server.SERVER_PORT,
    }
    if drives_page:
        ports["the page"] = int(urlsplit(env["SIGN_IN_WEB_APP_URL"]).port or 80)
    busy = [f"{what} ({port})" for what, port in ports.items() if listening(port)]
    if busy:
        print(
            "Something already listens where this suite starts its own: "
            + ", ".join(busy)
            + ". Stop it first; the suite never stops what it did not start.",
            file=sys.stderr,
        )
        return 2

    page = None
    code = 1
    steps = 6 if args.shell == "both" else 4
    number = 3
    try:
        say(f"1/{steps}  The environment: the provider, the test user, the bridge.")
        environment.start_provider(env)
        environment.ensure_test_user(env)
        environment.start_bridge(env)

        say(f"2/{steps}  A server of the test account.")
        server.start(env)

        if drives_page:
            say(
                f"{number}/{steps}  The Web app: built for this environment's bridge, served statically."
            )
            build = WEB_APP / "dist" if args.no_build else build_web_app(env)
            page = serve(build, ports["the page"])
            say(f"      The page is at {env['SIGN_IN_WEB_APP_URL']}")

            number += 1
            say(f"{number}/{steps}  The page, in a browser.")
            code = web_app.drive(
                env["SIGN_IN_WEB_APP_URL"].rstrip("/"), headed=args.headed
            )
            number += 1

        # After a failed page, the application is not driven: the environment
        # is not proven. Alone, it is.
        if args.shell == "electron" or (args.shell == "both" and code == 0):
            if page is not None:
                page.shutdown()
                page.server_close()
                page = None
            say(
                f"{number}/{steps}  The desktop application: built once, given this environment's bridge at start."
            )
            number += 1
            say(
                f"{number}/{steps}  The application, with the sign-in page in a scripted browser."
            )
            code = drive_electron(env, build=not args.no_build)
        elif args.shell == "both":
            say("The desktop application is not driven: the page's flow did not pass.")
    except Exception as error:  # noqa: BLE001 - reported, then everything is stopped
        print(f"Stopped: {type(error).__name__}: {error}", file=sys.stderr)
        code = 1
    finally:
        # The page lives in this process and goes with it in any case.
        if page is not None:
            page.shutdown()
            page.server_close()
        if args.keep:
            say("Kept up, as asked: the environment, the server, and the build.")
        else:
            say("Stopping what the suite started.")
            server.stop()
            environment.stop_bridge()
            say(f"Removing the Compose project “{environment.PROJECT}”…")
            environment.compose(env, "down", "--remove-orphans", "-v")

    say("The suite passed." if code == 0 else f"The suite failed ({code}).")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
