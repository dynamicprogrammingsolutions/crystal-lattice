"""Server-mode command-line flags shared by the server and ``service install``.

``crystal-lattice service install`` records the same flags the server
accepts, so the definitions live here once and :func:`server_args_from_namespace`
turns parsed values back into the argument list the supervisor passes to
the server.
"""

from __future__ import annotations

import argparse
from typing import Any


def add_server_arguments(parser: argparse.ArgumentParser) -> None:
    """Add ``--host``, ``--port`` and the Bonjour/bridge integration flags."""
    parser.add_argument(
        "--host",
        default=None,
        help="host to bind the API server to (default: 0.0.0.0 with --enable-bonjour, else 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="port to bind the API server to (default: auto-selected and persisted)",
    )
    parser.add_argument(
        "--enable-bonjour",
        action="store_true",
        help="advertise the HTTP API via Bonjour/mDNS (uses zeroconf)",
    )
    parser.add_argument(
        "--bonjour-port",
        type=int,
        default=None,
        help=("port to advertise over Bonjour (default: server port or 8000)"),
    )
    parser.add_argument(
        "--bonjour-service-name",
        type=str,
        default=None,
        help=(
            "Bonjour service name to advertise as " "(default: 'Agent Terminal App')"
        ),
    )

    parser.add_argument(
        "--bridge-url",
        type=str,
        default=None,
        help=(
            "Bridge WebSocket URL (e.g. ws://localhost:4000/ws/websocket). "
            "When provided, the server registers itself with the bridge "
            "and accepts proxied HTTP requests from paired clients."
        ),
    )
    parser.add_argument(
        "--enable-bridge",
        action="store_true",
        help=(
            "Enable bridge registration. The bridge URL is resolved from "
            "--bridge-url, .crystal/profile.json, ~/.crystal/projects.json, "
            "or application.bridge_url in config.json."
        ),
    )
    parser.add_argument(
        "--bridge-display-name",
        type=str,
        default=None,
        help=(
            "Human-friendly name for this server when registering with "
            "the bridge (default: 'Agent Terminal App')."
        ),
    )
    parser.add_argument(
        "--bridge-location",
        type=str,
        default=None,
        help="Optional location string reported to the bridge (e.g. 'Office')",
    )
    parser.add_argument(
        "--bridge-local-http-base",
        type=str,
        default=None,
        help=(
            "Base URL of the local HTTP server as seen from the bridge "
            "(default: the effective --host and --port)."
        ),
    )
    parser.add_argument(
        "--bridge-http-base",
        type=str,
        default=None,
        help=(
            "Public HTTP origin used by the server for bridge v2 body "
            "downloads/uploads (default: derived from --bridge-url)."
        ),
    )
    parser.add_argument(
        "--bridge-server-id",
        type=str,
        default=None,
        help=(
            "Optional stable server_id for this process when registering "
            "with the bridge (default: random UUID)."
        ),
    )
    parser.add_argument(
        "--bridge-exit-on-superseded",
        action="store_true",
        help=(
            "Exit the current process if the bridge indicates this server was "
            "superseded by a newer connection."
        ),
    )
    parser.add_argument(
        "--bridge-local-guard",
        action="store_true",
        help=(
            "Opt-in local single-instance guard for the bridge server_id "
            "(lockfile under ~/.crystal/bridge_locks)."
        ),
    )
    parser.add_argument(
        "--bridge-takeover-local",
        action="store_true",
        help=(
            "When --bridge-local-guard is enabled, attempt to SIGTERM the "
            "existing local process holding the lock and take over."
        ),
    )


def server_args_from_namespace(args: argparse.Namespace) -> list[str]:
    """Return the server flags set in *args* as a canonical argument list.

    Flags at their default (``None``/``False``) are omitted, so the recorded
    command line only contains what the user chose explicitly.
    """
    values: dict[str, Any] = vars(args)
    server_args: list[str] = []

    def add_value(flag: str, name: str) -> None:
        value = values.get(name)
        if value is not None and value != "":
            server_args.extend([flag, str(value)])

    add_value("--host", "host")
    add_value("--port", "port")
    if values.get("enable_bonjour"):
        server_args.append("--enable-bonjour")
    add_value("--bonjour-port", "bonjour_port")
    add_value("--bonjour-service-name", "bonjour_service_name")
    if values.get("enable_bridge"):
        server_args.append("--enable-bridge")
    add_value("--bridge-url", "bridge_url")
    add_value("--bridge-display-name", "bridge_display_name")
    add_value("--bridge-location", "bridge_location")
    add_value("--bridge-local-http-base", "bridge_local_http_base")
    add_value("--bridge-http-base", "bridge_http_base")
    add_value("--bridge-server-id", "bridge_server_id")
    for flag, name in (
        ("--bridge-exit-on-superseded", "bridge_exit_on_superseded"),
        ("--bridge-local-guard", "bridge_local_guard"),
        ("--bridge-takeover-local", "bridge_takeover_local"),
    ):
        if values.get(name):
            server_args.append(flag)
    return server_args


__all__ = ["add_server_arguments", "server_args_from_namespace"]
