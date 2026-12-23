"""Serve the built Web app from the server's own origin.

With the ``--web`` flag the server answers the Web app itself: the page and
the API share an origin, so the page connects to that server by itself and
needs no cross-origin setting.

The built bundle is tracked inside this package, under ``web/``. It is
refreshed from ``web/crystal-lattice-web`` by ``npm run web:bundle``, which
also has a check mode.
"""

from __future__ import annotations

import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Callable, NamedTuple

if TYPE_CHECKING:
    # Loaded when the Web app is installed: the command line loads this
    # module at its start, before the server and its dependencies are needed.
    from fastapi import FastAPI, Request
    from fastapi.responses import Response

WEB_BUNDLE_DIR = Path(__file__).resolve().parent / "web"
INDEX_NAME = "index.html"

#: Set before any other script of the page runs. The page reads it and
#: connects to the server that serves it.
MARKER_SCRIPT = "<script>window.__CRYSTAL_LATTICE_SERVED_BY_SERVER__ = true;</script>"

#: A path below one of these is the API's; the page is never answered there.
API_PREFIXES = ("/agents", "/application", "/events", "/server", "/sessions", "/api")

HEALTH_PATH = "/api/health"
OPEN_TIMEOUT_SECONDS = 60.0
OPEN_INTERVAL_SECONDS = 0.25


class WebBundleError(RuntimeError):
    """The built Web app is missing, or cannot be served."""


class Launch(NamedTuple):
    """What the ``--web`` flag leads to."""

    url: str
    open_browser: bool


def read_index(bundle_dir: Path = WEB_BUNDLE_DIR) -> str:
    """The start page, marked as served by its own server.

    The marker is the first element of the page's head, so it has run before
    any script of the page.
    """
    index = bundle_dir / INDEX_NAME
    try:
        page = index.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise WebBundleError(
            f"The built Web app is not in {bundle_dir}. "
            "Run `npm run web:bundle` in the repository, or reinstall the package."
        ) from exc
    if "<head>" not in page:
        raise WebBundleError(f"{index} has no head element to mark.")
    return page.replace("<head>", "<head>" + MARKER_SCRIPT, 1)


def resolve_asset(bundle_dir: Path, path: str) -> Path | None:
    """The file of the bundle that ``path`` names.

    ``None`` when there is no such file, or when the path leaves the bundle.
    """
    root = bundle_dir.resolve()
    candidate = (bundle_dir / path).resolve()
    if root not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def install_web_app(app: FastAPI, bundle_dir: Path = WEB_BUNDLE_DIR) -> None:
    """Make ``app`` serve the built Web app from ``/``.

    The route comes after the API's, so it answers only what the API does
    not. Calling it again with the same bundle changes nothing.
    """
    bundle_dir = Path(bundle_dir)
    if getattr(app.state, "web_bundle_dir", None) == bundle_dir:
        return
    page = read_index(bundle_dir)
    app.state.web_bundle_dir = bundle_dir

    from fastapi.responses import (  # type: ignore[reportMissingImports]
        FileResponse,
        HTMLResponse,
        JSONResponse,
        Response,
    )

    async def serve(request: Request) -> Response:
        # The parameter has no leading slash; the request's path has.
        if request.url.path in ("", "/", "/" + INDEX_NAME):
            # Never cached: a new bundle must be seen at once.
            return HTMLResponse(page, headers={"Cache-Control": "no-cache"})
        if request.url.path.startswith(API_PREFIXES):
            # The API's own answer to an unknown path.
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        asset = resolve_asset(bundle_dir, request.path_params["path"])
        if asset is None:
            # The page has no routes of its own. A file that is missing is an
            # error; anything else is the page.
            if "." in request.path_params["path"].rsplit("/", 1)[-1]:
                return Response(status_code=404)
            return HTMLResponse(page, headers={"Cache-Control": "no-cache"})
        # The name of a built file carries a hash of its content.
        return FileResponse(
            asset, headers={"Cache-Control": "public, max-age=31536000, immutable"}
        )

    app.router.add_route(
        "/{path:path}", serve, methods=["GET", "HEAD"], include_in_schema=False
    )


def loopback_url(host: str, port: int) -> str:
    """The address a browser on this machine opens for a server bound to
    ``host`` and ``port``."""
    if host in ("", "0.0.0.0"):
        host = "127.0.0.1"
    elif host == "::":
        host = "::1"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"http://{host}:{port}/"


def plan_launch(web: bool, no_open: bool, host: str, port: int) -> Launch | None:
    """What the flags ask for: ``None`` without ``--web``."""
    if not web:
        return None
    return Launch(loopback_url(host, port), open_browser=not no_open)


def open_when_ready(
    url: str,
    timeout: float = OPEN_TIMEOUT_SECONDS,
    open_browser: Callable[[str], object] = webbrowser.open,
    health_path: str = HEALTH_PATH,
) -> threading.Thread:
    """Open ``url`` in the browser once the server at it answers.

    Returns the thread that waits; it does not hold the process up. A server
    that does not answer within ``timeout`` is not opened.
    """
    health = url.rstrip("/") + health_path
    deadline = time.monotonic() + timeout

    def wait_and_open() -> None:
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(health, timeout=1):
                    break
            except (urllib.error.URLError, OSError, ValueError):
                time.sleep(OPEN_INTERVAL_SECONDS)
        else:
            return
        open_browser(url)

    thread = threading.Thread(
        target=wait_and_open, name="agent_terminal_app.open-web-app", daemon=True
    )
    thread.start()
    return thread
