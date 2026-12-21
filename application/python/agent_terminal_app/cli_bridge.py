"""``crystal-lattice bridge``: check a bridge address before it is set."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Callable

from .bridge_check import (
    CHECK_TIMEOUT_SECONDS,
    DEFAULT_BRIDGE_URL,
    BridgeAddressError,
    check_bridge,
    normalize_bridge_url,
    sign_in_words,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crystal-lattice bridge",
        description="Check a bridge address. Nothing is set by this command.",
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")
    sub.required = True

    check = sub.add_parser(
        "check",
        help="say whether a bridge answers at an address, and how it signs people in",
    )
    address = check.add_mutually_exclusive_group(required=True)
    address.add_argument(
        "--url",
        type=str,
        default=None,
        metavar="ADDRESS",
        help=(
            "a bridge address: a host such as bridgedemo.crystallattice.dev, "
            "or a WebSocket URL"
        ),
    )
    address.add_argument(
        "--default",
        action="store_true",
        help=f"the project's demonstration bridge ({DEFAULT_BRIDGE_URL})",
    )
    check.add_argument(
        "--timeout",
        type=float,
        default=CHECK_TIMEOUT_SECONDS,
        help=f"seconds to wait for an answer (default: {CHECK_TIMEOUT_SECONDS:g})",
    )
    check.add_argument(
        "--address-only",
        action="store_true",
        help="print the address as the server would use it, without asking the bridge",
    )
    check.add_argument(
        "--json", action="store_true", help="print machine-readable JSON"
    )
    return parser


def run_bridge_command(
    argv: list[str], *, stdout: Callable[[str], None] | None = None
) -> int:
    """Parse *argv* and execute one ``bridge`` verb; return the exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)  # exits 2 on usage errors
    emit = stdout if stdout is not None else (lambda line: print(line))
    return _check(args, emit)


def _check(args: argparse.Namespace, emit: Callable[[str], None]) -> int:
    raw = DEFAULT_BRIDGE_URL if args.default else args.url
    try:
        url = normalize_bridge_url(raw)
    except BridgeAddressError as exc:
        return _fail(args, emit, str(exc))
    if args.address_only:
        document = {"success": True, "action": "address", "url": url}
        emit(
            json.dumps(document, indent=2, sort_keys=True)
            if args.json
            else f"url: {url}"
        )
        return 0
    result = check_bridge(url, timeout=args.timeout)
    document = {
        "success": True,
        "action": "check",
        "url": result["url"],
        "http_base": result["http_base"],
        "reachable": result["reachable"],
        "error": result["error"],
        "sign_in": (
            sign_in_words(result["authentication"]) if result["reachable"] else None
        ),
        "authentication": result["authentication"],
    }
    if args.json:
        emit(json.dumps(document, indent=2, sort_keys=True))
    else:
        emit(_render(document))
    return 0 if result["reachable"] else 1


def _render(document: dict[str, Any]) -> str:
    lines = [
        f"url: {document['url']}",
        f"reachable: {'yes' if document['reachable'] else 'no'}",
    ]
    if document["reachable"]:
        lines.append(f"sign-in: {document['sign_in']}")
    elif document["error"]:
        lines.append(f"error: {document['error']}")
    return "\n".join(lines)


def _fail(args: argparse.Namespace, emit: Callable[[str], None], message: str) -> int:
    if getattr(args, "json", False):
        emit(json.dumps({"success": False, "error": message}, indent=2))
    else:
        emit(f"error: {message}")
    return 1


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - manual use
    return run_bridge_command(list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":  # pragma: no cover - manual use
    raise SystemExit(main())
