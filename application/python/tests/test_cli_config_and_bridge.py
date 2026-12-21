"""``crystal-lattice config`` and ``crystal-lattice bridge check``.

The editor is what protects a hand-maintained configuration: it must change
one value and nothing else. These tests compare whole texts.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import pytest

from agent_terminal_app.bridge_check import (
    DEFAULT_BRIDGE_URL,
    BridgeAddressError,
    check_bridge,
    normalize_bridge_url,
)
from agent_terminal_app.cli_bridge import run_bridge_command
from agent_terminal_app.cli_config import run_config_command, user_config_file
from agent_terminal_app.jsonedit import (
    JsonEditError,
    delete_value,
    get_value,
    set_value,
)


def run(argv: list[str]) -> tuple[int, str]:
    lines: list[str] = []
    code = run_config_command(argv, stdout=lines.append)
    return code, "\n".join(lines)


@pytest.fixture(autouse=True)
def _own_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No test can reach the user's configuration, named or not.

    ``~`` expands through ``HOME``; patching ``Path.home`` would not stop it.
    """
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))


# ---------------------------------------------------------------------------
# The editor
# ---------------------------------------------------------------------------

FOUR_SPACES = (
    "{\n"
    '    "agents": {"a": 1e-09, "b": [1, 2]},\n'
    '    "application": {\n'
    '        "limit": 50000,\n'
    '        "bridge_url": "wss://old.example/ws/websocket",\n'
    '        "empty": {},\n'
    '        "escaped": "\\u00e9"\n'
    "    },\n"
    '    "providers": null\n'
    "}\n"
)


def test_setting_a_string_changes_only_that_value() -> None:
    updated = set_value(
        FOUR_SPACES, "application.bridge_url", "wss://new.example/ws/websocket"
    )
    assert updated == FOUR_SPACES.replace(
        "wss://old.example/ws/websocket", "wss://new.example/ws/websocket"
    )
    assert (
        json.loads(updated)["application"]["bridge_url"]
        == "wss://new.example/ws/websocket"
    )
    # A number's spelling, an inline object, an escape, and null are untouched.
    assert '"a": 1e-09, "b": [1, 2]' in updated
    assert '"escaped": "\\u00e9"' in updated
    assert '"providers": null' in updated


@pytest.mark.parametrize(
    "indent",
    ["  ", "    ", "\t"],
)
def test_an_added_object_follows_the_files_indentation(indent: str) -> None:
    text = (
        "{\n"
        f'{indent}"application": {{\n'
        f'{indent * 2}"bridge_url": "wss://x/ws/websocket"\n'
        f"{indent}}}\n"
        "}\n"
    )
    updated = set_value(
        text, "application.bridge_auth", {"credentials_path": "~/auth.json"}
    )
    expected = (
        "{\n"
        f'{indent}"application": {{\n'
        f'{indent * 2}"bridge_url": "wss://x/ws/websocket",\n'
        f'{indent * 2}"bridge_auth": {{\n'
        f'{indent * 3}"credentials_path": "~/auth.json"\n'
        f"{indent * 2}}}\n"
        f"{indent}}}\n"
        "}\n"
    )
    assert updated == expected


def test_missing_parents_are_created_once_below_the_deepest_existing_one() -> None:
    updated = set_value(
        FOUR_SPACES, "application.bridge_auth.credentials_path", "~/auth.json"
    )
    document = json.loads(updated)
    assert document["application"]["bridge_auth"] == {"credentials_path": "~/auth.json"}
    assert updated.count('"bridge_auth"') == 1
    assert (
        '        "bridge_auth": {\n'
        '            "credentials_path": "~/auth.json"\n'
        "        }\n"
    ) in updated


def test_an_empty_object_receives_its_first_member_on_its_own_lines() -> None:
    updated = set_value(FOUR_SPACES, "application.empty.x", [1, {"y": "é"}])
    assert (
        '        "empty": {\n'
        '            "x": [\n'
        "                1,\n"
        "                {\n"
        '                    "y": "é"\n'
        "                }\n"
        "            ]\n"
        "        },\n"
    ) in updated


def test_an_inline_object_stays_inline() -> None:
    text = '{"application": {"bridge_url": "a", "other": 1}}\n'
    updated = set_value(text, "application.bridge_auth", {"k": [1]})
    assert (
        updated
        == '{"application": {"bridge_url": "a", "other": 1, "bridge_auth": {"k": [1]}}}\n'
    )


def test_a_multiline_value_can_be_replaced_by_a_short_one() -> None:
    text = '{\n  "a": {\n    "x": 1\n  },\n  "b": 2\n}\n'
    assert set_value(text, "a", None) == '{\n  "a": null,\n  "b": 2\n}\n'


def test_an_empty_or_whitespace_text_starts_a_document() -> None:
    assert set_value("", "application.bridge_url", "wss://x/ws/websocket") == (
        '{\n  "application": {\n    "bridge_url": "wss://x/ws/websocket"\n  }\n}\n'
    )
    assert set_value("  \n", "application.bridge_url", "wss://x/ws/websocket") == (
        '{\n  "application": {\n    "bridge_url": "wss://x/ws/websocket"\n  }\n}\n'
    )


@pytest.mark.parametrize("path", ["", "a..b", ".a", "a."])
def test_an_empty_path_part_is_refused(path: str) -> None:
    with pytest.raises(JsonEditError, match="invalid path"):
        set_value(FOUR_SPACES, path, 1)


def test_a_value_below_a_non_object_is_refused() -> None:
    with pytest.raises(
        JsonEditError, match="application.bridge_url is a string, not an object"
    ):
        set_value(FOUR_SPACES, "application.bridge_url.x", 1)
    with pytest.raises(JsonEditError, match="providers is null, not an object"):
        set_value(FOUR_SPACES, "providers.x", 1)


@pytest.mark.parametrize(
    "text",
    [
        "{// comment\n}",
        '{"a": 1,}',
        "{'a': 1}",
        '{"a": 1} {"b": 2}',
        '{"a": 01}',
        '{"a": NaN}',
        '{"a": "x\n"}',
        '{"a": 1 "b": 2}',
    ],
)
def test_text_that_is_not_strict_json_is_refused(text: str) -> None:
    with pytest.raises(JsonEditError):
        set_value(text, "a", 2)


def test_a_file_whose_top_level_is_not_an_object_is_refused() -> None:
    with pytest.raises(JsonEditError, match="not a JSON object"):
        set_value("[1, 2]", "a", 2)


def test_get_value_reports_whether_the_path_exists() -> None:
    assert get_value(FOUR_SPACES, "application.bridge_url") == (
        True,
        "wss://old.example/ws/websocket",
    )
    assert get_value(FOUR_SPACES, "application.missing") == (False, None)
    assert get_value(FOUR_SPACES, "application.bridge_url.x") == (False, None)
    assert get_value("", "a") == (False, None)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("agents.b", '{"agents": {"a": 1e-09}, "rest": [1]}'),
        ("agents.a", '{"agents": {"b": [1, 2]}, "rest": [1]}'),
        ("rest", '{"agents": {"a": 1e-09, "b": [1, 2]}}'),
        ("agents", '{"rest": [1]}'),
    ],
)
def test_deleting_a_member_keeps_the_rest_of_the_line_layout(
    path: str, expected: str
) -> None:
    text = '{"agents": {"a": 1e-09, "b": [1, 2]}, "rest": [1]}\n'
    updated, removed = delete_value(text, path)
    assert removed is True
    assert updated == expected + "\n"


def test_deleting_the_only_member_leaves_an_empty_object() -> None:
    updated, removed = delete_value('{\n  "a": {\n    "x": 1\n  }\n}\n', "a.x")
    assert removed is True
    assert updated == '{\n  "a": {}\n}\n'
    assert json.loads(updated) == {"a": {}}


def test_deleting_a_missing_path_changes_nothing() -> None:
    updated, removed = delete_value(FOUR_SPACES, "application.nothing")
    assert removed is False
    assert updated == FOUR_SPACES


def test_a_large_hand_maintained_file_keeps_its_shape() -> None:
    lines = ["{"]
    for index in range(2000):
        comma = "," if index < 1999 else ""
        lines.append(f'    "key_{index}": {{"n": {index}.50, "s": "v{index}"}}{comma}')
    lines.append("}")
    text = "\n".join(lines) + "\n"
    assert len(text) > 70000
    updated = set_value(text, "key_7.n", 8)
    assert updated == text.replace('"n": 7.50', '"n": 8')
    document = json.loads(updated)
    assert document["key_7"]["n"] == 8
    assert document["key_1999"] == {"n": 1999.5, "s": "v1999"}


# ---------------------------------------------------------------------------
# The config command
# ---------------------------------------------------------------------------


def test_get_prints_the_value_and_its_file(tmp_path: Path) -> None:
    file = tmp_path / "config.json"
    file.write_text('{"application": {"bridge_url": "wss://a/ws/websocket"}}\n')
    code, out = run(["get", "application.bridge_url", "--config", str(file)])
    assert code == 0
    assert out == (f"application.bridge_url = wss://a/ws/websocket (string) in {file}")
    code, out = run(["get", "application.missing", "--json", "--config", str(file)])
    assert code == 0
    document = json.loads(out)
    assert document["found"] is False
    assert document["value"] is None


def test_set_changes_one_value_and_reports_a_changed_kind(tmp_path: Path) -> None:
    file = tmp_path / "config.json"
    file.write_text(FOUR_SPACES)
    code, out = run(
        [
            "set",
            "application.bridge_url",
            "bridgedemo.crystallattice.dev",
            "--config",
            str(file),
        ]
    )
    assert code == 0
    assert "application.bridge_url = bridgedemo.crystallattice.dev (string)" in out
    assert file.read_text() == FOUR_SPACES.replace(
        "wss://old.example/ws/websocket", "bridgedemo.crystallattice.dev"
    )
    code, out = run(
        ["set", "application.limit", "many", "--type", "string", "--config", str(file)]
    )
    assert code == 0
    assert "note: application.limit was a number; it is now a string" in out


@pytest.mark.parametrize(
    ("value_type", "value", "expected"),
    [
        ("number", "60000", 60000),
        ("number", "1.5e3", 1500.0),
        ("boolean", "true", True),
        ("boolean", "False", False),
        (
            "object",
            '{"credentials_path": "~/a.json"}',
            {"credentials_path": "~/a.json"},
        ),
        ("array", '[1, "a"]', [1, "a"]),
    ],
)
def test_set_reads_the_value_as_its_type(
    tmp_path: Path, value_type: str, value: str, expected: Any
) -> None:
    file = tmp_path / "config.json"
    file.write_text("{}\n")
    code, out = run(
        ["set", "k", value, "--type", value_type, "--json", "--config", str(file)]
    )
    assert code == 0
    document = json.loads(out)
    assert document["value"] == expected
    assert document["type"] == value_type
    assert json.loads(file.read_text()) == {"k": expected}


@pytest.mark.parametrize(
    ("value_type", "value", "words"),
    [
        ("number", "abc", "is not a number; pass a JSON number with --type number"),
        ("number", "true", "is not a number; pass a JSON number with --type number"),
        ("boolean", "yes", "is not a boolean; pass true or false with --type boolean"),
        ("object", "[1]", "is not an object; pass JSON such as"),
        ("array", '{"a": 1}', "is not an array; pass JSON such as"),
    ],
)
def test_set_refuses_a_value_that_is_not_of_its_type(
    tmp_path: Path, value_type: str, value: str, words: str
) -> None:
    file = tmp_path / "config.json"
    file.write_text("{}\n")
    code, out = run(["set", "k", value, "--type", value_type, "--config", str(file)])
    assert code == 1
    assert out.startswith("error: ")
    assert words in out
    assert file.read_text() == "{}\n"


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("application.limit", "a number"),
        ("application.application", "an object"),
        ("agents.b", "an array"),
        ("providers", "null"),
    ],
)
def test_set_refuses_to_overwrite_a_non_string_without_a_type(
    tmp_path: Path, path: str, kind: str
) -> None:
    file = tmp_path / "config.json"
    file.write_text(
        FOUR_SPACES.replace('"empty": {}', '"application": {"x": true}').replace(
            '"limit": 50000', '"limit": 50000'
        )
    )
    code, out = run(["set", path, "text", "--config", str(file)])
    assert code == 1
    assert out.startswith("error: ")
    assert f"{path} is {kind} in {file}, and --type was not given. Pass" in out
    assert file.read_text() != ""  # unchanged, still there


def test_the_refusal_names_what_to_pass(tmp_path: Path) -> None:
    file = tmp_path / "config.json"
    file.write_text('{"application": {"tool_output_char_limit": 50000}}\n')
    code, out = run(
        [
            "set",
            "application.tool_output_char_limit",
            "60000",
            "--json",
            "--config",
            str(file),
        ]
    )
    assert code == 1
    assert json.loads(out) == {
        "success": False,
        "error": (
            f"application.tool_output_char_limit is a number in {file}, and --type "
            "was not given. Pass --type number to change it, or another --type for "
            "another kind."
        ),
    }


def test_unset_removes_the_value_and_says_when_there_is_none(tmp_path: Path) -> None:
    file = tmp_path / "config.json"
    file.write_text(FOUR_SPACES)
    code, out = run(["unset", "application.bridge_url", "--config", str(file)])
    assert code == 0
    assert out == f"application.bridge_url removed from {file}"
    assert "bridge_url" not in file.read_text()
    code, out = run(["unset", "application.bridge_url", "--config", str(file)])
    assert code == 0
    assert out == f"application.bridge_url is not set in {file}"


def test_the_project_configuration_is_preferred_over_the_users(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    (home / ".crystal").mkdir(parents=True)
    (home / ".crystal" / "config.json").write_text(
        '{"application": {"bridge_url": "user"}}\n'
    )
    project = tmp_path / "project"
    (project / ".crystal").mkdir(parents=True)
    (project / ".crystal" / "config.json").write_text(
        '{"application": {"bridge_url": "project"}}\n'
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(project)
    code, out = run(["get", "application.bridge_url"])
    assert code == 0
    assert out.endswith("(string) in " + str(project / ".crystal" / "config.json"))
    monkeypatch.chdir(tmp_path)
    code, out = run(["get", "application.bridge_url"])
    assert (
        out
        == f"application.bridge_url = user (string) in {home / '.crystal' / 'config.json'}"
    )
    assert user_config_file() == home / ".crystal" / "config.json"


def test_set_creates_a_file_only_when_it_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    code, out = run(["set", "application.bridge_url", "wss://x/ws/websocket"])
    assert code == 1
    assert "no configuration file found" in out
    named = tmp_path / "new.json"
    code, out = run(
        [
            "set",
            "application.bridge_url",
            "wss://x/ws/websocket",
            "--config",
            str(named),
        ]
    )
    assert code == 0
    assert json.loads(named.read_text()) == {
        "application": {"bridge_url": "wss://x/ws/websocket"}
    }
    assert not named.with_name("new.json.tmp").exists()
    code, out = run(
        ["get", "application.bridge_url", "--config", str(tmp_path / "missing.json")]
    )
    assert code == 1
    assert "configuration file not found" in out


def test_a_damaged_file_is_left_as_it_was(tmp_path: Path) -> None:
    file = tmp_path / "config.json"
    file.write_text('{"a": 1,}\n')
    code, out = run(["set", "a", "2", "--config", str(file)])
    assert code == 1
    assert out.startswith("error: expected a key")
    assert file.read_text() == '{"a": 1,}\n'


# ---------------------------------------------------------------------------
# bridge check
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        (
            "bridgedemo.crystallattice.dev",
            "wss://bridgedemo.crystallattice.dev/ws/websocket",
        ),
        (
            "  bridgedemo.crystallattice.dev/  ",
            "wss://bridgedemo.crystallattice.dev/ws/websocket",
        ),
        ("https://bridge.example", "wss://bridge.example/ws/websocket"),
        ("http://localhost:4000", "ws://localhost:4000/ws/websocket"),
        ("ws://localhost:4000/ws/websocket", "ws://localhost:4000/ws/websocket"),
        ("wss://bridge.example/custom/socket", "wss://bridge.example/custom/socket"),
        ("bridge.example:8443", "wss://bridge.example:8443/ws/websocket"),
    ],
)
def test_a_bare_host_becomes_the_websocket_url(address: str, expected: str) -> None:
    assert normalize_bridge_url(address) == expected


@pytest.mark.parametrize(
    "address",
    [
        "",
        "   ",
        "ftp://bridge.example",
        "bridge.example?token=x",
        "bridge.example#fragment",
        "wss://user:secret@bridge.example",
        "bridge.example:notaport",
        "wss://",
    ],
)
def test_an_address_that_is_not_a_bridge_address_is_refused(address: str) -> None:
    with pytest.raises(BridgeAddressError):
        normalize_bridge_url(address)


class _StubBridge(BaseHTTPRequestHandler):
    """Answers like a bridge's public authentication endpoint."""

    body: str = json.dumps(
        {"authentication": {"mode": "oidc", "issuer": "https://idp.example"}}
    )
    status: int = 200

    def do_GET(self) -> None:  # noqa: N802 - the name http.server calls
        if self.path != "/bridge/v1/authentication":
            self.send_response(404)
            self.end_headers()
            return
        payload = self.body.encode("utf-8")
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


@pytest.fixture()
def stub_bridge() -> Iterator[Any]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StubBridge)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _stub_url(server: Any) -> str:
    return f"ws://127.0.0.1:{server.server_address[1]}/ws/websocket"


def test_a_bridge_that_answers_is_reported_with_how_it_signs_people_in(
    stub_bridge: Any,
) -> None:
    result = check_bridge(_stub_url(stub_bridge))
    assert result["reachable"] is True
    assert result["error"] is None
    assert result["authentication"]["mode"] == "oidc"
    assert result["http_base"] == f"http://127.0.0.1:{stub_bridge.server_address[1]}"


def test_an_old_bridge_without_the_endpoint_answers_legacy(
    stub_bridge: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_StubBridge, "status", 404)
    result = check_bridge(_stub_url(stub_bridge))
    assert result["reachable"] is True
    assert result["authentication"] == {"mode": "legacy"}


def test_an_answer_that_is_not_a_bridge_is_not_reachable(
    stub_bridge: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_StubBridge, "body", "<html>sign in</html>")
    result = check_bridge(_stub_url(stub_bridge))
    assert result["reachable"] is True
    assert result["error"].endswith(
        "answered, but not with a bridge's authentication settings"
    )
    assert result["authentication"] is None


def test_no_answer_is_reported_not_reachable(stub_bridge: Any) -> None:
    url = f"ws://127.0.0.1:{stub_bridge.server_address[1]}/ws/websocket"
    stub_bridge.shutdown()
    stub_bridge.server_close()
    result = check_bridge(url, timeout=1.0)
    assert result["reachable"] is False
    assert result["error"].startswith("no bridge answered at ")


def test_bridge_check_prints_the_address_and_the_sign_in(stub_bridge: Any) -> None:
    lines: list[str] = []
    code = run_bridge_command(
        ["check", "--url", f"http://127.0.0.1:{stub_bridge.server_address[1]}"],
        stdout=lines.append,
    )
    assert code == 0
    assert lines[0].split("\n") == [
        f"url: {_stub_url(stub_bridge)}",
        "reachable: yes",
        "sign-in: an account",
    ]
    lines = []
    code = run_bridge_command(
        ["check", "--url", "ws://127.0.0.1:1/ws/websocket", "--timeout", "1", "--json"],
        stdout=lines.append,
    )
    assert code == 1
    document = json.loads(lines[0])
    assert document["success"] is True
    assert document["reachable"] is False
    assert document["sign_in"] is None


def test_an_address_can_be_read_without_asking_the_bridge() -> None:
    lines: list[str] = []
    code = run_bridge_command(
        ["check", "--default", "--address-only", "--json"], stdout=lines.append
    )
    assert code == 0
    assert json.loads(lines[0]) == {
        "success": True,
        "action": "address",
        "url": "wss://bridgedemo.crystallattice.dev/ws/websocket",
    }
    lines = []
    code = run_bridge_command(
        ["check", "--url", "bridge.example", "--address-only"], stdout=lines.append
    )
    assert code == 0
    assert lines[0] == "url: wss://bridge.example/ws/websocket"


def test_the_default_address_is_the_demonstration_bridge_and_is_never_assumed(
    stub_bridge: Any,
) -> None:
    assert DEFAULT_BRIDGE_URL == "wss://bridgedemo.crystallattice.dev/ws/websocket"
    lines: list[str] = []
    with pytest.raises(SystemExit) as excinfo:
        run_bridge_command(["check"], stdout=lines.append)
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit):
        run_bridge_command(
            ["check", "--url", "a.example", "--default"], stdout=lines.append
        )


@pytest.mark.integration
def test_the_demonstration_bridge_answers() -> None:
    result = check_bridge(DEFAULT_BRIDGE_URL)
    assert result["reachable"] is True, result["error"]
    assert result["authentication"]["mode"] in (
        "oidc",
        "local_open",
        "static_server_token",
    )
