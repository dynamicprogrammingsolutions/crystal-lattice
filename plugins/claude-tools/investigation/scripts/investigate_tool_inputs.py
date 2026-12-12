#!/usr/bin/env python3
"""Drive deterministic native Claude tool calls against an isolated fake API."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

from normalize_proxy_log import normalize_value

ROOT = Path(__file__).resolve().parents[2]
CLAUDE = str(Path.home() / ".local/share/claude/versions/2.1.346")


class ProbeServer(ThreadingHTTPServer):
    def __init__(self, tool: str, arguments: dict[str, Any]) -> None:
        super().__init__(("127.0.0.1", 0), ProbeHandler)
        self.tool = tool
        self.arguments = arguments
        self.results: list[dict[str, Any]] = []
        self.requests: list[dict[str, Any]] = []
        self.sent = False


class ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.reply_json({"data": [], "has_more": False})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        server = cast(ProbeServer, self.server)
        server.requests.append(body)
        if self.path.split("?")[0].endswith("count_tokens"):
            self.reply_json({"input_tokens": 1})
            return
        is_main = any(t.get("name") == server.tool for t in body.get("tools", []))
        for message in body.get("messages", []):
            content = message.get("content")
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_result":
                    server.results.append(block)
        if is_main and not server.sent:
            server.sent = True
            blocks = [
                {
                    "type": "tool_use",
                    "id": "toolu_probe",
                    "name": server.tool,
                    "input": server.arguments,
                }
            ]
            reason = "tool_use"
        else:
            blocks = [{"type": "text", "text": "PROBE_OK"}]
            reason = "end_turn"
        message = {
            "id": "msg_probe",
            "type": "message",
            "role": "assistant",
            "model": body["model"],
            "content": blocks,
            "stop_reason": reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        if not body.get("stream"):
            self.reply_json(message)
            return
        events: list[dict[str, Any]] = [
            {
                "type": "message_start",
                "message": {**message, "content": [], "stop_reason": None},
            }
        ]
        for index, block in enumerate(blocks):
            if block["type"] == "tool_use":
                start = {**block, "input": {}}
                delta = {
                    "type": "input_json_delta",
                    "partial_json": json.dumps(block["input"]),
                }
            else:
                start = {"type": "text", "text": ""}
                delta = {"type": "text_delta", "text": block["text"]}
            events.extend(
                [
                    {
                        "type": "content_block_start",
                        "index": index,
                        "content_block": start,
                    },
                    {"type": "content_block_delta", "index": index, "delta": delta},
                    {"type": "content_block_stop", "index": index},
                ]
            )
        events.extend(
            [
                {
                    "type": "message_delta",
                    "delta": {"stop_reason": reason, "stop_sequence": None},
                    "usage": {"output_tokens": 1},
                },
                {"type": "message_stop"},
            ]
        )
        data = "".join(
            f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
        ).encode()
        self.respond(data, "text/event-stream")

    def reply_json(self, body: dict[str, Any]) -> None:
        self.respond(json.dumps(body).encode(), "application/json")

    def respond(self, data: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        pass


def run_case(
    name: str, tool: str, arguments: dict[str, Any], *, claude: str
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="claude-input-probe-") as directory:
        root = Path(directory)
        workspace = root / "workspace"
        workspace.mkdir()
        config = root / "config"
        config.mkdir()
        (workspace / "large.txt").write_text(
            "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ\n" * 8000
        )
        (workspace / "matches.txt").write_text("one fox two fox\nno match\nfox\n")
        payload = {
            key: (
                value.replace("<WORKSPACE>", str(workspace))
                if isinstance(value, str)
                else value
            )
            for key, value in arguments.items()
        }
        server = ProbeServer(tool, payload)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        env = {
            key: os.environ[key]
            for key in ("PATH", "HOME", "SHELL", "TMPDIR", "LANG")
            if key in os.environ
        }
        env.update(
            {
                "CLAUDE_CONFIG_DIR": str(config),
                "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
                "ANTHROPIC_API_KEY": "probe",
                "ANTHROPIC_AUTH_TOKEN": "probe",
                "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-sonnet-5-5",
                "ANTHROPIC_SMALL_FAST_MODEL": "claude-sonnet-5-5",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
                "DISABLE_AUTOUPDATER": "1",
                "DISABLE_TELEMETRY": "1",
                "ENABLE_TOOL_SEARCH": "false",
            }
        )
        try:
            result = subprocess.run(
                [
                    claude,
                    "-p",
                    "--verbose",
                    "--output-format",
                    "stream-json",
                    "--setting-sources",
                    "project",
                    "--strict-mcp-config",
                    "--mcp-config",
                    '{"mcpServers":{}}',
                    "--no-session-persistence",
                    "--permission-mode",
                    "bypassPermissions",
                    "--model",
                    "claude-sonnet-5-5",
                    "--tools",
                    tool,
                    "--",
                    "Execute the requested tool probe and reply PROBE_OK.",
                ],
                cwd=workspace,
                env=env,
                text=True,
                capture_output=True,
                timeout=90,
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        replacements = {
            str(workspace.resolve()): "<WORKSPACE>",
            str(workspace): "<WORKSPACE>",
            str(root.resolve()): "<PROBE>",
            str(root): "<PROBE>",
        }
        results = normalize_value(server.results, replacements)
        if result.returncode or not results:
            raise RuntimeError(
                f"{name}: exit={result.returncode}, results={len(results)}, stderr={result.stderr[-500:]}"
            )
        for block in results:
            content = block.get("content")
            if isinstance(content, str) and len(content) > 4000:
                block["content_chars"] = len(content)
                block["content"] = (
                    content[:2000] + "\n<PROBE_PREVIEW_OMISSION>\n" + content[-1000:]
                )
        return {
            "case": name,
            "claude_version": subprocess.check_output(
                [claude, "--version"], text=True
            ).strip(),
            "tool": tool,
            "arguments": arguments,
            "results": results,
            "request_count": len(server.requests),
            "auxiliary_message_lengths": [
                sum(len(str(m.get("content", ""))) for m in r.get("messages", []))
                for r in server.requests
                if not r.get("tools")
            ],
        }


CASES = {
    "read-large-default": ("Read", {"file_path": "<WORKSPACE>/large.txt"}),
    "read-large-allowed": (
        "Read",
        {"file_path": "<WORKSPACE>/large.txt", "allow_large": True},
    ),
    "read-range-default": (
        "Read",
        {"file_path": "<WORKSPACE>/large.txt", "offset": 1, "limit": 8000},
    ),
    "read-range-allowed": (
        "Read",
        {
            "file_path": "<WORKSPACE>/large.txt",
            "offset": 1,
            "limit": 8000,
            "allow_large": True,
        },
    ),
    "grep-only-matching": (
        "Grep",
        {
            "pattern": "fox",
            "path": "<WORKSPACE>/matches.txt",
            "output_mode": "content",
            "-o": True,
        },
    ),
    "grep-only-matching-no-lines": (
        "Grep",
        {
            "pattern": "fox",
            "path": "<WORKSPACE>/matches.txt",
            "output_mode": "content",
            "-o": True,
            "-n": False,
        },
    ),
    "grep-only-matching-count": (
        "Grep",
        {
            "pattern": "fox",
            "path": "<WORKSPACE>/matches.txt",
            "output_mode": "count",
            "-o": True,
        },
    ),
    "fetch-offset-zero": (
        "WebFetch",
        {
            "url": "https://www.rfc-editor.org/rfc/rfc2606.txt",
            "prompt": "Summarize the page.",
            "offset": 0,
        },
    ),
    "fetch-offset-middle": (
        "WebFetch",
        {
            "url": "https://www.rfc-editor.org/rfc/rfc2606.txt",
            "prompt": "Summarize the page.",
            "offset": 1000,
        },
    ),
    "fetch-offset-large": (
        "WebFetch",
        {
            "url": "https://www.rfc-editor.org/rfc/rfc2606.txt",
            "prompt": "Summarize the page.",
            "offset": 100000,
        },
    ),
    "fetch-long-page": (
        "WebFetch",
        {
            "url": "https://www.rfc-editor.org/rfc/rfc9110.txt",
            "prompt": "Summarize the page.",
            "offset": 0,
        },
    ),
    "fetch-long-continuation": (
        "WebFetch",
        {
            "url": "https://www.rfc-editor.org/rfc/rfc9110.txt",
            "prompt": "Summarize the page.",
            "offset": 100000,
        },
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["all", *CASES], default="all")
    parser.add_argument("--claude", default=CLAUDE)
    args = parser.parse_args()
    destination = ROOT / "investigation/fixtures/tool-inputs"
    destination.mkdir(parents=True, exist_ok=True)
    for name in CASES if args.case == "all" else [args.case]:
        tool, arguments = CASES[name]
        result = run_case(name, tool, arguments, claude=args.claude)
        (destination / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
        print(
            json.dumps({"case": name, "results": result["results"]})[:1600], flush=True
        )


if __name__ == "__main__":
    main()
