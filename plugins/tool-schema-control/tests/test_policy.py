from __future__ import annotations

from copy import deepcopy

import pytest
from agent_core import AgentCore
from agent_core.tool_interop import ToolInteropError
from agent_core.tool_schema import ToolSchema
from agent_core.types import ToolDescriptor
from plugins.echo_openai_like_provider import EchoOpenAILikeProvider
from tool_schema_control import ToolSchemaControl
from tool_schema_control.policy import prepare, prepare_payload


PARAMS = {
    "type": "object",
    "required": ["query"],
    "properties": {
        "query": {"type": "string", "description": "old"},
        "files": {
            "type": "array",
            "items": {"type": "object", "properties": {"a/b~": {"type": "string"}}},
        },
    },
}
SCHEMA = {"name": "Search", "description": "Original", "input_schema": PARAMS}
D = ToolDescriptor("provider_a", "Search", SCHEMA, {"description": "Original"})
POLICY = {
    "tool_schema_defaults": {
        "Search": {
            "description": "Default",
            "parameter_descriptions": {"query": "Default query"},
        }
    },
    "tool_schema_overrides": {
        "Search": {
            "parameter_descriptions": {
                "query": "New",
                "/properties/files/items/properties/a~1b~0": "Nested",
            }
        }
    },
}


@pytest.mark.parametrize(
    "schema",
    [
        SCHEMA,
        {"type": "function", "name": "Search", "parameters": PARAMS},
        {"type": "function", "function": {"name": "Search", "parameters": PARAMS}},
    ],
)
def test_immutable_description_edits(schema):
    before = deepcopy(schema)
    t = ToolDescriptor("plugin", "Search", schema)
    result = prepare(POLICY, [t], [t])[0]
    view = ToolSchema(result.schema)
    assert result.metadata["description"] == view.body["description"] == "Default"
    assert view.inputs()["/properties/query"]["description"] == "New"
    assert (
        view.inputs()["/properties/files/items/properties/a~1b~0"]["description"]
        == "Nested"
    )
    assert view.body[view.parameter_key]["required"] == ["query"]
    assert schema == before
    with pytest.raises(ToolInteropError):
        view.edit(None, {"/properties": "bad"})


def test_custom_and_opaque_schemas():
    custom = ToolSchema(
        {"type": "custom", "name": "Patch", "format": {"type": "grammar"}}
    )
    assert custom.edit("Patch text", {}) == {**custom.raw, "description": "Patch text"}
    with pytest.raises(ToolInteropError):
        custom.edit(None, {"field": "text"})
    opaque = ToolSchema({"type": "web_search_preview"})
    with pytest.raises(ToolInteropError):
        opaque.edit("text", {})


def test_qualified_gating_conflicts_and_unavailable_entries():
    other = ToolDescriptor("provider_b", "Search", SCHEMA)
    with pytest.raises(ValueError, match="ambiguous"):
        prepare(POLICY, [D, other], [D, other])
    cfg = {
        "tool_schema_overrides": {
            "a": {
                "selector": {"plugin_name": "provider_a", "tool_name": "Search"},
                "enabled": False,
            },
            "Absent": {"description": "Inactive"},
        }
    }
    assert prepare(cfg, [D, other], [D, other]) == [other]
    assert prepare({**cfg, "disable_all_tools": True}, [D, other], [D, other]) == []
    assert (
        prepare({"tool_schema_overrides": {"Search": {"enabled": True}}}, [], [D]) == []
    )
    with pytest.raises(ValueError, match="tool_choice"):
        prepare_payload(
            cfg,
            {"tools": [SCHEMA], "tool_choice": {"type": "tool", "name": "Search"}},
            [D],
            [],
        )
    payload, report = prepare_payload(
        cfg, {"tools": [SCHEMA], "tool_choice": "auto"}, [D], [], inspect=True
    )
    assert "tools" not in payload and "tool_choice" not in payload
    assert report["inactive"] == ["Absent"] and not report["tools"][0]["advertised"]


def test_extra_body_and_builtin_definitions():
    cfg = {
        "tool_schema_overrides": {
            "web_search": {"enabled": False},
            "Search": {"description": "Edited"},
        }
    }
    data = {
        "tools": [SCHEMA],
        "extra_body": {
            "tools": [SCHEMA, {"name": "web_search", "type": "web_search_20250305"}],
            "keep": 1,
        },
    }
    payload, report = prepare_payload(cfg, data, [], [], inspect=True)
    assert payload["extra_body"] == {"keep": 1} and payload["tools"] == [
        {**SCHEMA, "description": "Edited"}
    ]
    assert report["provider_tools"] == payload["tools"]
    assert (
        report["tools"][1]["plugin_name"] is None
        and not report["tools"][1]["advertised"]
    )
    assert not report["tools"][1]["editable"]


def test_action_through_real_core_preserves_session_and_inspects_inputs():
    core = AgentCore()
    core.register_provider(EchoOpenAILikeProvider)
    core.register_feature(ToolSchemaControl)
    cfg = {"model": "echo", "tools": [SCHEMA], **POLICY}
    session = core.create_session()
    original = core.export_session(session)
    new, result = core.execute_session_action(
        session, cfg, "tool_schema_control", "inspect_tools", {}
    )
    assert core.export_session(new) == original
    row = result["data"]["tools"][0]
    assert row["contributed"] == SCHEMA and row["effective"]["description"] == "Default"
    assert row["sources"]["parameter_descriptions.query"] == "tool_schema_overrides"
    assert any(item["description"] == "Nested" for item in row["inputs"])
    # The echo provider does not advertise any tools in its payload.
    assert result["data"]["provider_tools"] == []
    assert "unavailable_tools:" in result["display"]["body"]
    assert "Nested" not in result["display"]["body"]


def test_provider_options_are_not_exposed_in_inspection():
    server_tool = {
        "type": "web_search",
        "user_location": {"city": "private"},
        "secret": "hidden",
    }
    payload, data = prepare_payload({}, {"tools": [server_tool]}, [], [], inspect=True)
    assert payload["tools"] == [server_tool]
    assert data["provider_tools"] == [{"type": "web_search"}]
    assert "private" not in str(data) and "hidden" not in str(data)


def test_whole_map_edit_and_invalid_parameter_diagnostic():
    with pytest.raises(ToolInteropError, match="unknown input path"):
        prepare(
            {
                "tool_schema_overrides": {
                    "Search": {"parameter_descriptions": {"missing": "bad"}}
                }
            },
            [D],
            [D],
        )
    with pytest.raises(ValueError, match="description must be text"):
        prepare(
            {"tool_schema_overrides": {"Search": {"description": {"$code": "3"}}}},
            [D],
            [D],
        )
    cfg = {
        "tool_schema_defaults": {"Search": {"enabled": False}},
        "tool_schema_overrides": {"Search": {"enabled": True}},
    }
    assert prepare(cfg, [D], [D]) == [D]
    assert prepare(cfg, [], [D]) == []


def test_global_gating_clears_provider_only_choices_and_empty_tools():
    payload = {
        "tools": [SCHEMA],
        "tool_choice": "auto",
        "extra_body": {"tools": [{"type": "web_search"}], "tool_choice": "required"},
    }
    updated, report = prepare_payload(
        {"disable_all_tools": True}, payload, [D], [], inspect=True
    )
    assert updated == {"extra_body": {}}
    assert report["provider_tools"] == []
    assert not any(row["advertised"] for row in report["tools"])


def test_qualified_edit_of_one_duplicate_preserves_the_other_in_conversion():
    other = ToolDescriptor("provider_b", "Search", SCHEMA)
    config = {
        "tool_schema_overrides": {
            "second": {
                "selector": {"plugin_name": "provider_b", "tool_name": "Search"},
                "description": "Second only",
            }
        }
    }
    prepared = prepare(config, [D, other], [D, other])
    assert prepared[0].schema is SCHEMA
    assert prepared[1].schema["description"] == "Second only"
    supplied = {"tools": [tool.schema for tool in prepared]}
    payload, data = prepare_payload(
        config, supplied, [D, other], prepared, inspect=True
    )
    assert [tool["description"] for tool in payload["tools"]] == [
        "Original",
        "Second only",
    ]
    assert [row["provider_schema"]["description"] for row in data["tools"]] == [
        "Original",
        "Second only",
    ]


def test_display_uses_converted_schemas_and_only_public_provider_fields():
    import yaml
    from tool_schema_control.display import format_inspection

    function = {
        "type": "function",
        "function": {"name": "Search", "parameters": PARAMS, "strict": True},
    }
    custom = {
        "name": "Patch",
        "type": "custom",
        "format": {"type": "grammar", "definition": "start: 'é'\n  | 'x'"},
    }
    builtin = {"type": "web_search", "user_location": {"city": "PRIVATE"}}
    text = "Line one\n# Literal Markdown\n```\n{{NAME}}"
    config = {
        "tool_schema_overrides": {
            "Search": {"description": text},
            "Absent": {"enabled": False},
        }
    }
    _, data = prepare_payload(
        config, {"tools": [function, custom, builtin]}, [D], [D], inspect=True
    )
    body = format_inspection(data)
    assert "description: |" in body
    assert "PRIVATE" not in body and "Original" not in body
    report = yaml.safe_load(body)
    assert report["inactive_settings"] == ["Absent"]
    tools = {item["name"]: item for item in report["tools"]}
    assert tools["Search"]["plugin"] == "provider_a"
    assert tools["Search"]["format"] == ToolSchema(function).format_id
    assert tools["Search"]["schema"] == data["provider_tools"][0]
    assert tools["Search"]["schema"]["function"]["description"] == text
    assert tools["Patch"]["schema"] == custom
    assert tools["web_search"]["schema"] == {"type": "web_search"}
    assert "plugin" not in tools["web_search"]
    _, disabled = prepare_payload(
        {"disable_all_tools": True}, {}, [D], [], inspect=True
    )
    assert yaml.safe_load(format_inspection(disabled)) == {
        "tools": [],
        "unavailable_tools": [{"name": "Search", "plugin": "provider_a"}],
    }
