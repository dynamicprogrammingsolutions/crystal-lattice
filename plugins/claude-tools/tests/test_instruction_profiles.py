from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from claude_tools import (
    ClaudeBashTool,
    ClaudeGrepTool,
    ClaudeReadTool,
    ClaudeWebFetchTool,
)
from claude_tools.instructions import bash_instruction_values, render_template
from tool_compat_shared.search_engine import grep_search

ROOT = Path(__file__).resolve().parents[1]


def test_native_capture_inputs_and_sonnet_command_guidance() -> None:
    config = {"bash_cwd_persistence": False, "bash_cmd_guidance": ""}
    tool = ClaudeBashTool()
    schema = tool.get_tool_schemas(tool.init(config))[0]
    assert "does not persist" in schema["description"]
    assert "IMPORTANT: Avoid" not in schema["description"]
    assert (
        render_template("{{CWD_GUIDANCE}}", bash_instruction_values(config))
        in schema["description"]
    )


def test_custom_templates_and_parameters_are_one_pass() -> None:
    tool = ClaudeBashTool()
    config = {
        "bash_description_template": "{{CMD_GUIDANCE}} / {{CWD_GUIDANCE}}",
        "bash_cmd_guidance": "literal {{CWD_GUIDANCE}}",
        "bash_cwd_guidance": "actual cwd guidance",
        "bash_parameter_descriptions": {"command": "{{CMD_GUIDANCE}}"},
    }
    schema = tool.get_tool_schemas(tool.init(config))[0]
    assert schema["description"] == "literal {{CWD_GUIDANCE}} / actual cwd guidance"
    assert (
        schema["input_schema"]["properties"]["command"]["description"]
        == "literal {{CWD_GUIDANCE}}"
    )
    assert schema["input_schema"]["required"] == ["command"]
    assert schema["input_schema"]["properties"]["timeout"]["type"] == "number"


def test_default_input_descriptions_do_not_claim_native_background_or_sandbox_behavior() -> (
    None
):
    tool = ClaudeBashTool()
    schema = tool.get_tool_schemas(tool.init({"shell_timeout_ms": 1500}))[0]
    fields = schema["input_schema"]["properties"]
    assert "1500" in fields["timeout"]["description"]
    assert "does not limit" in fields["run_in_background"]["description"]
    assert (
        "does not provide a sandbox"
        in fields["dangerouslyDisableSandbox"]["description"]
    )


@pytest.mark.parametrize(
    ("tool_type", "config", "marker"),
    [
        (
            ClaudeReadTool,
            {"read_image_guidance": "CUSTOM_IMAGE_GUIDANCE"},
            "CUSTOM_IMAGE_GUIDANCE",
        ),
        (
            ClaudeWebFetchTool,
            {"web_fetch_pagination_guidance": "CUSTOM_PAGE_GUIDANCE"},
            "CUSTOM_PAGE_GUIDANCE",
        ),
    ],
)
def test_additional_guidance_is_overrideable(
    tool_type, config: dict, marker: str
) -> None:
    tool = tool_type()
    assert marker in tool.get_tool_schemas(tool.init(config))[0]["description"]


def test_bash_cap_preserves_head_tail_failure_and_cwd(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    tool = ClaudeBashTool()
    state = tool.init({"working_directory": str(tmp_path), "max_output_chars": 160})
    command = "cd sub && " + shlex.join(
        [sys.executable, "-c", "print('START' + 'x'*1000 + 'END'); raise SystemExit(7)"]
    )
    result = tool.execute_tool("Bash", {"command": command}, state)
    assert result["success"] is False
    assert result["text"].startswith("Exit code 7\nSTART")
    assert result["text"].endswith("END")
    assert "output truncated" in result["text"]
    assert len(result["text"]) == 160
    assert result["anthropic_content"][0]["content"] == result["text"]
    assert result["metadata"]["bash"]["end_cwd"] == "sub"


def test_read_allow_large_changes_default_line_window_and_honors_budget(
    tmp_path: Path,
) -> None:
    path = tmp_path / "large.txt"
    path.write_text(
        "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ\n" * 8000
    )
    tool = ClaudeReadTool()
    state = tool.init(
        {"working_directory": str(tmp_path), "max_file_size": 1024 * 1024}
    )
    refused = tool.execute_tool("Read", {"file_path": str(path)}, state)
    observed = json.loads(
        (
            ROOT / "investigation/fixtures/tool-inputs/read-large-default.json"
        ).read_text()
    )
    assert refused["success"] is False
    assert "256KB" in refused["text"]
    assert (
        "allow_large" in refused["text"]
        and "allow_large" in observed["results"][0]["content"]
    )
    result = tool.execute_tool(
        "Read", {"file_path": str(path), "allow_large": True}, state
    )
    assert result["success"] is True
    assert result["text"].endswith("8001\t")
    assert (
        len(result["text"])
        == json.loads(
            (
                ROOT / "investigation/fixtures/tool-inputs/read-large-allowed.json"
            ).read_text()
        )["results"][0]["content_chars"]
    )
    bounded = tool.init({"working_directory": str(tmp_path), "max_file_size": 1000})
    assert (
        tool.execute_tool(
            "Read", {"file_path": str(path), "allow_large": True}, bounded
        )["success"]
        is False
    )
    assert tool.execute_tool(
        "Read", {"file_path": str(path), "offset": 3, "limit": 1}, bounded
    )["text"].startswith("3\t")


@pytest.mark.parametrize("use_rg", [True, False])
def test_only_matching_preserves_matches_order_and_unicode(
    tmp_path: Path, use_rg: bool
) -> None:
    path = tmp_path / "matches.txt"
    path.write_text("préfix z:fox z:cat\nz:fox\n")
    result = grep_search(
        r"fox|cat",
        search_path=str(path),
        display_root=str(tmp_path),
        only_matching=True,
        use_rg=use_rg,
    )
    assert result["ok"]
    assert [(r["line_number"], r["line"]) for r in result["results"]] == [
        (1, "fox"),
        (1, "cat"),
        (2, "fox"),
    ]


def test_grep_only_matching_matches_native_result(tmp_path: Path) -> None:
    path = tmp_path / "matches.txt"
    path.write_text("one fox two fox\nno match\nfox\n")
    tool = ClaudeGrepTool()
    result = tool.execute_tool(
        "Grep",
        {"pattern": "fox", "path": str(path), "output_mode": "content", "-o": True},
        tool.init({"working_directory": str(tmp_path)}),
    )
    native = json.loads(
        (
            ROOT / "investigation/fixtures/tool-inputs/grep-only-matching.json"
        ).read_text()
    )
    assert result["text"] == native["results"][0]["content"]


@pytest.mark.parametrize("use_rg", [True, False])
def test_only_matching_does_not_change_count_mode(tmp_path: Path, use_rg: bool) -> None:
    path = tmp_path / "matches.txt"
    path.write_text("fox fox\nfox\n")
    result = grep_search(
        "fox",
        search_path=str(path),
        display_root=str(tmp_path),
        only_matching=True,
        count_mode=True,
        use_rg=use_rg,
    )
    assert result["results"] == [{"path": str(path), "count": 2}]


@pytest.mark.parametrize("use_rg", [True, False])
@pytest.mark.parametrize("pattern", ["*.py *.ts", "*.py,*.ts", "*.{py,ts}"])
def test_native_glob_filter_separators_and_braces(
    tmp_path: Path, use_rg: bool, pattern: str
) -> None:
    for name in ("a.py", "b.ts", "c.txt"):
        (tmp_path / name).write_text("needle\n")
    result = grep_search(
        "needle",
        search_path=str(tmp_path),
        display_root=str(tmp_path),
        glob_pattern=pattern,
        names_only=True,
        use_rg=use_rg,
    )
    assert {Path(item["path"]).name for item in result["results"]} == {"a.py", "b.ts"}


@pytest.mark.integration
def test_fetch_http_pages_and_cache_are_distinct(tmp_path: Path) -> None:
    from claude_tools.claude_web_fetch_tool import _rate_limit_cache, _result_cache

    _rate_limit_cache.clear()
    _result_cache.clear()
    tool = ClaudeWebFetchTool()
    state = tool.init(
        {"working_directory": str(tmp_path), "web_fetch_max_content_chars": 100}
    )
    base = {
        "url": "https://www.rfc-editor.org/rfc/rfc2606.txt",
        "prompt": "Read the text.",
    }
    first = tool.execute_tool("WebFetch", {**base, "offset": 0}, state)
    second = tool.execute_tool("WebFetch", {**base, "offset": 100}, state)
    assert first["success"] and second["success"]
    assert "offset: 100." in first["text"]
    assert "offset: 200." in second["text"]
    assert first["text"] != second["text"]
    assert (
        tool.execute_tool("WebFetch", {**base, "offset": 0}, state)["text"]
        == first["text"]
    )
    beyond = tool.execute_tool("WebFetch", {**base, "offset": 100000}, state)
    assert beyond["success"] and "Nothing left to read" in beyond["text"]


def test_wheel_has_instruction_resources_and_real_consumer(tmp_path: Path) -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            "--no-deps",
            "--no-build-isolation",
            "--wheel-dir",
            str(tmp_path),
            str(ROOT),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    wheel = next(tmp_path.glob("claude_tools-*.whl"))
    source = (
        "import sys; sys.path.insert(0,sys.argv[1]); "
        "import claude_tools; from claude_tools import ClaudeReadTool; "
        "assert sys.argv[1] in claude_tools.__file__; "
        "t=ClaudeReadTool(); s=t.get_tool_schemas(t.init({}))[0]; "
        "assert 'allow_large' in s['input_schema']['properties']; "
        "assert '{{' not in s['description']"
    )
    subprocess.run(
        [sys.executable, "-I", "-c", source, str(wheel)],
        check=True,
        capture_output=True,
        text=True,
    )
