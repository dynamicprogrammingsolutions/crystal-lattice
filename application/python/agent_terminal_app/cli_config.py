"""``crystal-lattice config``: read and change one value of a configuration file.

The command changes one value and leaves the rest of the file's text as it
is (see :mod:`agent_terminal_app.jsonedit`). Without ``--type`` a new key is
a string, and an existing value that is not a string is refused: writing a
string over a number is nearly always a mistake, so the command says what it
found and what to pass instead.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Callable

from .jsonedit import (
    JsonEditError,
    delete_value,
    get_value,
    json_type_name,
    set_value,
)

TYPES = ("string", "number", "boolean", "object", "array")
EXIT_ERROR = 1


def user_config_file() -> Path:
    return Path("~/.crystal/config.json").expanduser()


def find_config_file(explicit: str | None) -> Path | None:
    """The file to use: *explicit*, or the first one the search finds."""
    if explicit:
        return Path(explicit).expanduser()
    for candidate in [Path.cwd() / ".crystal" / "config.json", user_config_file()]:
        if candidate.is_file():
            return candidate
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crystal-lattice config",
        description=(
            "Read or change one value of a JSON configuration file. A value is "
            "addressed by a dotted path such as application.bridge_url."
        ),
        allow_abbrev=False,
    )
    file_flag = argparse.ArgumentParser(add_help=False)
    file_flag.add_argument(
        "--config",
        type=str,
        default=None,
        metavar="FILE",
        help=(
            "the configuration file (default: ./.crystal/config.json, "
            "then ~/.crystal/config.json)"
        ),
    )
    output_flag = argparse.ArgumentParser(add_help=False)
    output_flag.add_argument(
        "--json", action="store_true", help="print machine-readable JSON"
    )
    sub = parser.add_subparsers(dest="verb", metavar="<verb>")
    sub.required = True

    get = sub.add_parser(
        "get", parents=[file_flag, output_flag], help="print one value"
    )
    get.add_argument("path", help="a dotted path such as application.bridge_url")

    set_parser = sub.add_parser(
        "set", parents=[file_flag, output_flag], help="change one value"
    )
    set_parser.add_argument("path", help="a dotted path such as application.bridge_url")
    set_parser.add_argument("value", help="the new value")
    set_parser.add_argument(
        "--type",
        dest="value_type",
        choices=TYPES,
        default=None,
        help=(
            "how to read the value: a string by default; number, boolean, "
            "object, and array read it as JSON. Without it, an existing value "
            "that is not a string is refused."
        ),
    )

    unset = sub.add_parser(
        "unset", parents=[file_flag, output_flag], help="remove one value"
    )
    unset.add_argument("path", help="a dotted path such as application.bridge_url")
    return parser


def coerce_value(raw: str, value_type: str) -> Any:
    """Read *raw* as a value of *value_type*; raise :class:`ValueError`."""
    if value_type == "string":
        return raw
    stripped = raw.strip()
    if value_type == "boolean":
        lowered = stripped.lower()
        if lowered in ("true", "false"):
            return lowered == "true"
        raise ValueError(
            f"{raw!r} is not a boolean; pass true or false with --type boolean"
        )
    try:
        decoded = json.loads(stripped)
    except ValueError:
        decoded = None
    if value_type == "number":
        if isinstance(decoded, (int, float)) and not isinstance(decoded, bool):
            return decoded
        raise ValueError(
            f"{raw!r} is not a number; pass a JSON number with --type number"
        )
    if value_type == "object":
        if isinstance(decoded, dict):
            return decoded
        raise ValueError(
            f"{raw!r} is not an object; pass JSON such as "
            '\'{"key": "value"}\' with --type object'
        )
    if isinstance(decoded, list):
        return decoded
    raise ValueError(
        f"{raw!r} is not an array; pass JSON such as '[1, 2]' with --type array"
    )


def _kind_words(kind: str) -> str:
    """``an object``, ``an array``, ``null``, or ``a <kind>``."""
    if kind == "object":
        return "an object"
    if kind == "array":
        return "an array"
    return kind if kind == "null" else f"a {kind}"


def type_refusal(path: str, existing: Any, file: Path) -> str:
    """The message that refuses to overwrite a non-string without ``--type``."""
    kind = json_type_name(existing)
    where = str(file)
    return (
        f"{path} is {_kind_words(kind)} in {where}, and --type was not given. "
        f"Pass --type {kind if kind != 'null' else 'string'} to "
        f"{'change it' if kind != 'null' else 'set a string'}, or another "
        "--type for another kind."
    )


def _write_atomic(path: Path, text: str) -> None:
    """Write *text* to *path* through a temporary file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    if path.exists():
        shutil.copymode(path, temporary)
    os.replace(temporary, path)


def _emit(
    args: argparse.Namespace, emit: Callable[[str], None], document: dict[str, Any]
) -> None:
    if args.json:
        emit(json.dumps(document, indent=2, sort_keys=True))
        return
    emit(_render(document))


def _render(document: dict[str, Any]) -> str:
    action = document["action"]
    if action == "unset":
        if document.get("removed"):
            return f"{document['path']} removed from {document['file']}"
        return f"{document['path']} is not set in {document['file']}"
    value = document.get("value")
    shown = (
        json.dumps(value, ensure_ascii=False) if document["type"] != "string" else value
    )
    line = f"{document['path']} = {shown} ({document['type']}) in {document['file']}"
    if action == "get" and not document.get("found"):
        return f"{document['path']} is not set in {document['file']}"
    notes = document.get("notes") or []
    return "\n".join([line, *notes])


def _fail(args: argparse.Namespace, emit: Callable[[str], None], message: str) -> int:
    if getattr(args, "json", False):
        emit(json.dumps({"success": False, "error": message}, indent=2))
    else:
        emit(f"error: {message}")
    return EXIT_ERROR


def run_config_command(
    argv: list[str], *, stdout: Callable[[str], None] | None = None
) -> int:
    """Parse *argv* and execute one ``config`` verb; return the exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)  # exits 2 on usage errors
    emit = stdout if stdout is not None else (lambda line: print(line))
    try:
        return _run(args, emit)
    except (JsonEditError, ValueError) as exc:
        return _fail(args, emit, str(exc))
    except OSError as exc:
        return _fail(args, emit, str(exc))


def _run(args: argparse.Namespace, emit: Callable[[str], None]) -> int:
    if args.verb == "get":
        return _get(args, emit)
    if args.verb == "set":
        return _set(args, emit)
    return _unset(args, emit)


def _get(args: argparse.Namespace, emit: Callable[[str], None]) -> int:
    file = find_config_file(args.config)
    if file is None or not file.is_file():
        return _fail(args, emit, _no_file_message(file))
    text = file.read_text(encoding="utf-8")
    found, value = get_value(text, args.path)
    document = {
        "success": True,
        "action": "get",
        "path": args.path,
        "file": str(file),
        "found": found,
        "value": value,
        "type": json_type_name(value) if found else None,
    }
    _emit(args, emit, document)
    return 0


def _no_file_message(file: Path | None) -> str:
    if file is not None:
        return (
            f"configuration file not found: {file}. Only 'config set' creates "
            "a file, and only for a file named with --config."
        )
    looked = ", ".join(
        str(candidate) for candidate in (".crystal/config.json", user_config_file())
    )
    return (
        f"no configuration file found; looked in {looked}. Pass --config FILE "
        "to name one."
    )


def _set(args: argparse.Namespace, emit: Callable[[str], None]) -> int:
    try:
        value = coerce_value(args.value, args.value_type or "string")
    except ValueError as exc:
        return _fail(args, emit, str(exc))
    file = find_config_file(args.config)
    if file is None:
        return _fail(args, emit, _no_file_message(None))
    if file.is_file():
        text = file.read_text(encoding="utf-8")
    elif args.config:
        text = ""
    else:
        return _fail(args, emit, _no_file_message(file))
    found, existing = get_value(text, args.path) if text.strip() else (False, None)
    notes: list[str] = []
    if found and args.value_type is None and not isinstance(existing, str):
        return _fail(args, emit, type_refusal(args.path, existing, file))
    if found and json_type_name(existing) != json_type_name(value):
        notes.append(
            f"note: {args.path} was {_kind_words(json_type_name(existing))}; "
            f"it is now {_kind_words(json_type_name(value))}"
        )
    updated = set_value(text, args.path, value)
    if updated != text:
        _write_atomic(file, updated)
    document = {
        "success": True,
        "action": "set",
        "path": args.path,
        "file": str(file),
        "value": value,
        "type": json_type_name(value),
        "changed": updated != text,
        "previous_type": json_type_name(existing) if found else None,
        "notes": notes,
    }
    _emit(args, emit, document)
    return 0


def _unset(args: argparse.Namespace, emit: Callable[[str], None]) -> int:
    file = find_config_file(args.config)
    if file is None or not file.is_file():
        return _fail(args, emit, _no_file_message(file))
    text = file.read_text(encoding="utf-8")
    updated, removed = delete_value(text, args.path)
    if removed:
        _write_atomic(file, updated)
    document = {
        "success": True,
        "action": "unset",
        "path": args.path,
        "file": str(file),
        "removed": removed,
    }
    _emit(args, emit, document)
    return 0


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - manual use
    return run_config_command(list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":  # pragma: no cover - manual use
    raise SystemExit(main())
