"""Exercise session command discovery and inspection through the public frontends."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from prompt_toolkit.completion import CompleteEvent
from prompt_toolkit.document import Document

from agent_app.command_ui import CommandCatalogError
from agent_terminal_app import terminal
from agent_terminal_app.terminal_app import TerminalApplication


ROOT = Path(__file__).resolve().parents[3]


def _frontend(tmp_path: Path) -> TerminalApplication:
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "plugin_cache_dir": str(tmp_path / "plugin-cache"),
                "providers": {
                    "local": {
                        "provider": "openai_compatible",
                        "model": "default",
                        "base_url": "http://127.0.0.1:1/v1",
                        "api_key": "PRIVATE_API_KEY",
                    }
                },
                "plugins": [
                    "plugins.openai_provider.OpenAICompatibleProvider",
                    "plugins.openai_tools_extension.OpenAIToolsExtension",
                    f"path:{ROOT / 'plugins' / 'tool-schema-control'}",
                ],
                "agents": {
                    "demo": {
                        "provider": "local",
                        "tools": [
                            {
                                "type": "function",
                                "function": {
                                    "name": "Search",
                                    "description": "Find a file",
                                    "parameters": {
                                        "type": "object",
                                        "properties": {"path": {"type": "string"}},
                                    },
                                },
                            }
                        ],
                        "$variants": [
                            {
                                "$when": {"model": "alternate"},
                                "tool_schema_defaults": {
                                    "Search": {
                                        "description": "Alternate model\nSecond line"
                                    }
                                },
                            }
                        ],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    return TerminalApplication(config_path=config, session_root=tmp_path / "sessions")


def _cli(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    paths = [
        ROOT / path
        for path in (
            "application/python",
            "core/python",
        )
    ]
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_terminal_app",
            "--config",
            str(tmp_path / "config.json"),
            "--sessions-dir",
            str(tmp_path / "sessions"),
            "tools",
            *args,
        ],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, paths))},
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


@pytest.mark.integration
def test_tools_cli_uses_only_selected_session_and_preserves_it(tmp_path: Path) -> None:
    frontend = _frontend(tmp_path)
    try:
        first = frontend.start_new_session("demo").session_id
        second = frontend.start_new_session("demo").session_id
        frontend.update_override("model", "alternate")
        frontend.update_override(
            "tool_schema_overrides",
            {
                "Search": {"parameter_descriptions": {"path": "Literal {{PATH}}"}},
            },
        )
        before = frontend.agent_app.get_session_file_state(second)
        text = _cli(tmp_path, "--session", second)
        assert text.returncode == 0, text.stderr
        assert text.stdout.startswith("tools:\n")
        assert "description: |" in text.stdout and "Alternate model" in text.stdout
        assert (
            "Literal {{PATH}}" in text.stdout and "PRIVATE_API_KEY" not in text.stdout
        )
        raw = _cli(tmp_path, "--format", "json", f"--session={second}")
        assert raw.returncode == 0, raw.stderr
        assert "PRIVATE_API_KEY" not in raw.stdout
        data = json.loads(raw.stdout)
        schema = data["provider_tools"][0]["function"]
        assert schema["description"] == "Alternate model\nSecond line"
        assert (
            schema["parameters"]["properties"]["path"]["description"]
            == "Literal {{PATH}}"
        )
        assert frontend.agent_app.get_session_file_state(second) == before
        original = _cli(tmp_path, "--session", first)
        assert original.returncode == 0 and "Find a file" in original.stdout
        assert "Alternate model" not in original.stdout
        help_text = _cli(tmp_path, "--session", first, "--help")
        assert help_text.returncode == 0 and "--format {text,json}" in help_text.stdout
        for args, message in [
            ([], "--session"),
            (["--session", "missing"], "not found"),
            (["--session", first, "--session", second], "exactly once"),
        ]:
            invalid = _cli(tmp_path, *args)
            assert invalid.returncode != 0 and message in invalid.stderr
        frontend.set_session_plugins(["openai_compatible", "openai_tools"])
        disabled = _cli(tmp_path, "--session", second)
        assert disabled.returncode != 0 and "unavailable" in disabled.stderr
        assert "Search" not in disabled.stdout
    finally:
        frontend.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_tools_slash_follows_active_session_without_saving(
    tmp_path: Path,
) -> None:
    frontend = _frontend(tmp_path)
    try:
        session = frontend.start_new_session("demo", persist=False)
        output: list[str] = []
        await terminal._handle_slash_command(frontend, "/help", output.append, {})
        assert any("/tools" in line for line in output)
        completer = terminal.SlashCommandCompleter(lambda: frontend)
        assert any(
            item.text == "tools"
            for item in completer.get_completions(Document("/too"), CompleteEvent())
        )
        with pytest.raises(CommandCatalogError, match="collisions"):
            frontend.slash_command_elements(reserved_names=["tools"])
        output.clear()
        await terminal._handle_slash_command(frontend, "/tools", output.append, {})
        assert "Find a file" in "\n".join(output), output
        assert frontend.session == session
        assert frontend.agent_app.load_session_record(session.session_id) is None
        frontend.start_new_session("demo")
        frontend.update_override("model", "alternate")
        before = frontend.agent_app.get_session_file_state(frontend.session_id)
        output.clear()
        await terminal._handle_slash_command(frontend, "/tools", output.append, {})
        assert "Alternate model" in "\n".join(output), output
        assert frontend.agent_app.get_session_file_state(frontend.session_id) == before
        frontend.set_session_plugins(["openai_compatible", "openai_tools"])
        assert frontend.match_slash_command(["tools"])[0] is None
    finally:
        frontend.close()
