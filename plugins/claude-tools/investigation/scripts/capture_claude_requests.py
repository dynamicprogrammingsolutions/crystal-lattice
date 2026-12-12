#!/usr/bin/env python3
# Copyright 2026 Dynamic Programming Solutions Kft.
# Licensed under the Apache License, Version 2.0. See ../../LICENSE.

"""Capture Claude Code prompts and schemas against a local fake Messages API."""

from __future__ import annotations

import argparse
import difflib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
from typing import Any, cast

from investigate_system_message import STANDARD_TOOLS, _primary_request
from normalize_proxy_log import contains_user_home_path, normalize_value


PLUGIN_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODELS = [
    "claude-opus-5-5",
    "claude-sonnet-5-5",
    "claude-haiku-5-5",
    "claude-opus-4-8",
    "claude-sonnet-4-6",
    "claude-haiku-4-5-20251001",
    "opus",
    "sonnet",
    "haiku",
    "qwen3-coder-next:cloud",
]
PROFILES = {
    "none": "",
    "standard": STANDARD_TOOLS,
    "default": "default",
    "eager": "default",
}
SENTINEL = "CLAUDE_REQUEST_CAPTURE_OK"


class CaptureServer(ThreadingHTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), CaptureHandler)
        self.requests: list[dict[str, Any]] = []


class CaptureHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        self._respond({"data": [], "has_more": False})

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length))
        server = cast(CaptureServer, self.server)
        server.requests.append(
            {
                "url": self.path,
                "headers": {
                    key.lower(): value
                    for key, value in self.headers.items()
                    if key.lower()
                    in {"user-agent", "anthropic-version", "anthropic-beta"}
                },
                "body": body,
            }
        )
        if self.path.split("?")[0].endswith("/count_tokens"):
            self._respond({"input_tokens": 1})
            return
        if not self.path.split("?")[0].endswith("/messages"):
            self._respond({})
            return
        message = {
            "id": "msg_local_capture",
            "type": "message",
            "role": "assistant",
            "model": body.get("model", "capture-model"),
            "content": [{"type": "text", "text": SENTINEL}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        if not body.get("stream"):
            self._respond(message)
            return
        events = [
            {
                "type": "message_start",
                "message": {**message, "content": [], "stop_reason": None},
            },
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "text_delta", "text": SENTINEL},
            },
            {"type": "content_block_stop", "index": 0},
            {
                "type": "message_delta",
                "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                "usage": {"output_tokens": 1},
            },
            {"type": "message_stop"},
        ]
        data = "".join(
            f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
        ).encode()
        self._respond_bytes(data, "text/event-stream; charset=utf-8")

    def _respond(self, body: dict[str, Any]) -> None:
        self._respond_bytes(json.dumps(body).encode(), "application/json")

    def _respond_bytes(self, data: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        pass


def normalize_capture(value: Any, replacements: dict[str, str]) -> Any:
    normalized = normalize_value(value, replacements)
    if isinstance(normalized, str):
        normalized = re.sub(
            r"(cc_version=\d+\.\d+\.\d+)\.[a-zA-Z0-9]+",
            r"\1.<BUILD_HASH>",
            normalized,
        )
        return re.sub(r"\bcch=[^;\s]+", "cch=<CACHE_HASH>", normalized)
    if isinstance(normalized, list):
        return [normalize_capture(item, {}) for item in normalized]
    if isinstance(normalized, dict):
        return {
            key: (
                "<USER_ID>"
                if key in {"user_id", "device_id"}
                else normalize_capture(item, {})
            )
            for key, item in normalized.items()
        }
    return normalized


def system_text(capture: dict[str, Any]) -> str:
    """Render behavioral/identity blocks, excluding the volatile billing block."""
    return (
        "\n\n---\n\n".join(
            block["text"]
            for block in capture["system"]
            if isinstance(block, dict)
            and isinstance(block.get("text"), str)
            and not block["text"].startswith("x-anthropic-billing-header:")
        ).strip()
        + "\n"
    )


def context_text(capture: dict[str, Any]) -> str:
    return (
        "\n\n".join(
            f"## {message['role']}\n\n"
            + (
                content
                if isinstance(content := message.get("content"), str)
                else "\n\n".join(block.get("text", "") for block in content or [])
            )
            for message in capture["messages"]
        )
        + "\n"
    )


def deferred_tools(capture: dict[str, Any]) -> list[str]:
    match = re.search(
        r"The following deferred tools .*?load tool schemas before calling them:\n(.*?)(?:\n\n|\Z)",
        context_text(capture),
        re.DOTALL,
    )
    return sorted(match.group(1).splitlines()) if match else []


def capture_request(
    *, claude: str, version: str, model: str, profile: str
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="claude-request-capture-") as directory:
        root = Path(directory)
        workspace = root / "workspace"
        config_dir = root / "config"
        workspace.mkdir()
        config_dir.mkdir()
        (workspace / "README.md").write_text("Isolated Claude request capture.\n")
        server = CaptureServer()
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        settings = {
            "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
            "ANTHROPIC_API_KEY": "local-capture-key",
            "ANTHROPIC_AUTH_TOKEN": "local-capture-token",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            "DISABLE_AUTOUPDATER": "1",
            "DISABLE_TELEMETRY": "1",
            "DISABLE_ERROR_REPORTING": "1",
        }
        # Pin auxiliary models without overriding the haiku alias being measured.
        if model != "haiku":
            settings["ANTHROPIC_SMALL_FAST_MODEL"] = model
            settings["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = model
        if profile == "eager":
            settings["ENABLE_TOOL_SEARCH"] = "false"
        # Do not inherit provider credentials, user settings, or feature flags.
        env = {
            key: os.environ[key]
            for key in (
                "PATH",
                "HOME",
                "TMPDIR",
                "LANG",
                "LC_ALL",
                "SHELL",
                "SYSTEMROOT",
            )
            if key in os.environ
        }
        env.update(settings)
        env["CLAUDE_CONFIG_DIR"] = str(config_dir)
        command = [
            claude,
            "-p",
            "--verbose",
            "--output-format",
            "stream-json",
            "--setting-sources",
            "project",
            "--settings",
            json.dumps({"env": settings}),
            "--strict-mcp-config",
            "--mcp-config",
            '{"mcpServers":{}}',
            "--no-session-persistence",
            "--model",
            model,
            "--tools",
            PROFILES[profile],
            "--permission-mode",
            "bypassPermissions",
            f"Reply with exactly {SENTINEL}.",
        ]
        try:
            result = subprocess.run(
                command,
                cwd=workspace,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
                check=False,
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        primary = _primary_request(
            [
                request
                for request in server.requests
                if request["url"].split("?")[0].endswith("/messages")
            ]
        )
        if primary is None:
            raise RuntimeError(
                f"No Messages request for {model}/{profile}: {result.stderr[-1000:]}"
            )
        events = []
        for line in result.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        final = next(
            (event for event in reversed(events) if event.get("type") == "result"), {}
        )
        if (
            result.returncode
            or final.get("is_error")
            or final.get("result") != SENTINEL
        ):
            raise RuntimeError(
                f"Claude capture failed for {model}/{profile}: "
                f"exit={result.returncode}, result={final.get('result')!r}, "
                f"stderr={result.stderr[-1000:]}"
            )
        body = primary["body"]
        snapshot = normalize_capture(
            {
                "claude_version": version,
                "requested_model": model,
                "profile": profile,
                "model": body.get("model"),
                "headers": primary["headers"],
                "system": body.get("system", []),
                "messages": body.get("messages", []),
                "tools": body.get("tools", []),
                "request_options": {
                    key: body[key]
                    for key in (
                        "thinking",
                        "output_config",
                        "max_tokens",
                        "context_management",
                    )
                    if key in body
                },
                "request_count": len(server.requests),
                "cli_returncode": result.returncode,
                "final_result": final["result"],
            },
            {
                re.sub(
                    r"[^a-zA-Z0-9]", "-", str(workspace.resolve())
                ): "<WORKSPACE_KEY>",
                str(workspace.resolve()): "<WORKSPACE>",
                str(workspace): "<WORKSPACE>",
                str(config_dir.resolve()): "<CLAUDE_CONFIG_DIR>",
                str(config_dir): "<CLAUDE_CONFIG_DIR>",
                str(root): "<CAPTURE_DIR>",
                root.resolve().as_posix(): "<CAPTURE_DIR>",
            },
        )
        serialized = json.dumps(snapshot)
        if (
            contains_user_home_path(serialized)
            or "local-capture-key" in serialized
            or "local-capture-token" in serialized
        ):
            raise RuntimeError("Capture contains an unnormalized path or credential")
        return snapshot


def compare_captures(before: Path, after: Path, output: Path) -> list[dict[str, Any]]:
    output.mkdir(parents=True, exist_ok=True)
    changes = []
    for path in sorted(before.glob("*/*.json")):
        relative = path.relative_to(before)
        other = after / relative
        if not other.exists():
            continue
        old, new = json.loads(path.read_text()), json.loads(other.read_text())
        old_tools = {tool["name"]: tool for tool in old["tools"]}
        new_tools = {tool["name"]: tool for tool in new["tools"]}
        common = old_tools.keys() & new_tools.keys()
        changed = sorted(name for name in common if old_tools[name] != new_tools[name])
        changes.append(
            {
                "capture": relative.as_posix(),
                "before_model": old["model"],
                "after_model": new["model"],
                "system_changed": system_text(old) != system_text(new),
                "tools_added_to_initial_request": sorted(
                    new_tools.keys() - old_tools.keys()
                ),
                "tools_no_longer_in_initial_request": sorted(
                    old_tools.keys() - new_tools.keys()
                ),
                "after_deferred_tool_names": deferred_tools(new),
                "tools_changed": changed,
                "input_schemas_changed": sorted(
                    name
                    for name in common
                    if old_tools[name].get("input_schema")
                    != new_tools[name].get("input_schema")
                ),
                "input_fields_added": {
                    name: sorted(
                        new_tools[name]
                        .get("input_schema", {})
                        .get("properties", {})
                        .keys()
                        - old_tools[name]
                        .get("input_schema", {})
                        .get("properties", {})
                        .keys()
                    )
                    for name in sorted(common)
                    if new_tools[name]
                    .get("input_schema", {})
                    .get("properties", {})
                    .keys()
                    - old_tools[name]
                    .get("input_schema", {})
                    .get("properties", {})
                    .keys()
                },
            }
        )
        for kind, old_text, new_text in (
            ("system", system_text(old), system_text(new)),
            ("context", context_text(old), context_text(new)),
            (
                "tools",
                json.dumps(old_tools, indent=2, sort_keys=True) + "\n",
                json.dumps(new_tools, indent=2, sort_keys=True) + "\n",
            ),
        ):
            diff = "".join(
                difflib.unified_diff(
                    old_text.splitlines(keepends=True),
                    new_text.splitlines(keepends=True),
                    fromfile=f"{before.name}/{relative}",
                    tofile=f"{after.name}/{relative}",
                )
            )
            (output / f"{relative.parent.name}-{relative.stem}.{kind}.diff").write_text(
                diff
            )
    (output / "summary.json").write_text(json.dumps(changes, indent=2) + "\n")
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude", default="claude")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument(
        "--profiles", nargs="+", choices=list(PROFILES), default=["standard"]
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PLUGIN_ROOT / "investigation/fixtures/cli-requests",
    )
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    parser.add_argument("--report-dir", type=Path)
    args = parser.parse_args()
    if args.compare:
        if args.report_dir is None:
            parser.error("--compare requires --report-dir")
        print(
            json.dumps(
                compare_captures(args.compare[0], args.compare[1], args.report_dir),
                indent=2,
            )
        )
        return 0
    claude = shutil.which(args.claude)
    if claude is None:
        parser.error(f"Claude executable not found: {args.claude}")
    version = subprocess.check_output([claude, "--version"], text=True).split()[0]
    for profile in args.profiles:
        destination = args.output_root / version / profile
        destination.mkdir(parents=True, exist_ok=True)
        for model in args.models:
            capture = capture_request(
                claude=claude, version=version, model=model, profile=profile
            )
            name = re.sub(r"[^a-zA-Z0-9_.-]", "_", model)
            (destination / f"{name}.json").write_text(
                json.dumps(capture, indent=2, sort_keys=True) + "\n"
            )
            (destination / f"{name}.system.md").write_text(system_text(capture))
            (destination / f"{name}.context.md").write_text(context_text(capture))
            print(
                json.dumps(
                    {
                        "version": version,
                        "requested_model": model,
                        "model": capture["model"],
                        "profile": profile,
                        "tools": [tool["name"] for tool in capture["tools"]],
                        "system_sha256": hashlib.sha256(
                            system_text(capture).encode()
                        ).hexdigest(),
                    }
                ),
                flush=True,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
