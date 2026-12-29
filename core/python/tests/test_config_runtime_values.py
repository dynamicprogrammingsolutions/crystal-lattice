"""Configuration composition through the application and its public resolver."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_app import AgentApplication
from agent_app.config import (
    build_agent_config,
    load_resolved_config,
    resolve_request_config,
)
from agent_app.config_variants import resolve_config_variants


def _document(root: Path, agent: dict) -> Path:
    path = root / "config.json"
    path.write_text(
        json.dumps(
            {
                "plugins": ["plugins.echo_openai_like_provider.EchoOpenAILikeProvider"],
                "providers": {
                    "echo": {"provider": "echo_openai_like", "model": "base"}
                },
                "agents": {"demo": {"provider": "echo", **agent}},
            }
        )
    )
    return path


@pytest.mark.parametrize("local", [False, True])
def test_per_key_variant_replaces_only_the_named_child(local):
    old = {"$template": "Hello {{NAME}}", "variables": {"NAME": "Ada"}}
    new = {"$code": "'Replacement text'"}
    child = {"description": old, "parameter_descriptions": {"arg": "Input"}}
    rule = {"$merge": {"shallow": ["description"]}, "description": new}
    base = {"defaults": {"Example": child}}
    owner = child if local else base
    owner["$variants"] = [
        {
            "$when": {"model": "other"},
            **(rule if local else {"defaults": {"Example": rule}}),
        }
    ]
    result, errors = resolve_config_variants(base, selector={"model": "other"})
    assert not errors
    assert result["defaults"]["Example"] == {
        "description": new,
        "parameter_descriptions": {"arg": "Input"},
    }


def test_application_and_packaging_share_literal_safe_document_loading(tmp_path):
    folder = tmp_path / "more"
    folder.mkdir()
    quoted = {
        "$variants": "literal",
        "$merge": "literal",
        "$include": "missing.json",
        "$code": "2 + 3",
    }
    (folder / "value.json").write_text(
        json.dumps({"label": "${env:TEST_RUNTIME_LABEL}", "literal": {"$raw": quoted}})
    )
    (folder / "extra.json").write_text(
        json.dumps(
            {
                "$include": "value.json",
                "expression": {"$code": "'${env:TEST_RUNTIME_LABEL}'"},
            }
        )
    )
    path = _document(
        tmp_path, {"$include": "more/extra.json", "root": {"$raw": quoted}}
    )
    env = {"TEST_RUNTIME_LABEL": "loaded"}
    resolved, errors, _ = load_resolved_config(path, env_overrides=env)
    assert not errors
    base = build_agent_config(resolved, "demo")
    assert base["label"] == "loaded"
    assert base["expression"]["$code"] == "'${env:TEST_RUNTIME_LABEL}'"
    app = AgentApplication(str(path), str(tmp_path / "sessions"), env_overrides=env)
    _, app_base, session = app.create_session_ephemeral("demo")
    assert app_base == base
    for config in [
        resolve_request_config(base, {}),
        app.resolve_effective_config(app_base, session),
    ]:
        assert config["literal"] == config["root"] == quoted
        assert config["expression"] == "${env:TEST_RUNTIME_LABEL}"


def test_selected_definitions_only_with_data_overrides(tmp_path):
    helper = tmp_path / "labels.py"
    helper.write_text('def count(config):\n    return str(config["count"])\n')
    base = {
        "$runtime": {"labels": str(helper), "unused": str(tmp_path / "missing.py")},
        "count": 1,
        "masked": {"$code": "1/0"},
        "flag": {"$code": "False"},
        "nothing": {"$code": "None"},
        "items": {"$code": "[0, {'$code': '2+3'}]"},
        "text": {
            "$template": "{{COUNT}} items",
            "variables": {"COUNT": {"$code": "labels.count(CONFIG)"}},
        },
        "$variants": [
            {"$when": {"model": "other"}, "text": {"$template": "Total {{COUNT}}"}},
            {"$when": {"model": "unselected"}, "bad": {"$code": "1/0"}},
        ],
    }
    overrides = {
        "masked": None,
        "model": "other",
        "count": 8,
        "data": {"$code": "1/0"},
        "$runtime": {"labels": "missing.py"},
    }
    result = resolve_request_config(base, overrides)
    assert result["text"] == "Total 8"
    assert (
        result["masked"] is None
        and result["flag"] is False
        and result["nothing"] is None
    )
    assert result["items"] == [0, {"$code": "2+3"}]
    assert result["data"] == overrides["data"]
    assert "$runtime" not in result
    assert base["count"] == 1


def test_template_binding_types_literal_and_escape():
    cfg = {
        "a": {
            "$template": r"\{{A}} {{A}} {{B}} {{unknown}}",
            "variables": {"A": "{{B}}", "B": "x"},
        },
        "b": {"$template": "{{NAME}}", "variables": {"$code": "{'NAME':'Ada'}"}},
    }
    assert resolve_request_config(cfg, None) == {
        "a": "{{A}} {{B}} x {{unknown}}",
        "b": "Ada",
    }


@pytest.mark.parametrize(
    "definition",
    [
        {"$template": "x", "variables": {"$code": "'string'"}},
        {"$template": "x", "variables": {"A": 1}},
        {"$template": "x", "variables": {}, "$code": "2"},
        {"$code": "object()"},
        {"$code": 'float("nan")'},
        {"$code": "1 / 0"},
        {"$code": 'CONFIG["secret"] + 1'},
        {"$code": "1", "memoize_on": "invalid"},
    ],
)
def test_invalid_runtime_value_is_bounded_and_identified(definition):
    with pytest.raises(ValueError, match=r"group\.value") as exc:
        resolve_request_config(
            {"group": {"value": definition}, "secret": "private-information"}, None
        )
    assert "private-information" not in str(exc.value)


def test_session_cache_invalidates_for_inputs_definition_and_helper(tmp_path):
    helper = tmp_path / "helpers.py"
    calls = tmp_path / "calls.log"
    source = f"""from pathlib import Path

def label(config):
    with Path({str(calls)!r}).open('a') as log:
        log.write('called\\n')
    return config['count']
"""
    helper.write_text(source)
    path = _document(
        tmp_path,
        {
            "$runtime": {"helpers": str(helper)},
            "count": 2,
            "value": {"$code": "helpers.label(CONFIG)", "memoize_on": ["count"]},
        },
    )
    app = AgentApplication(str(path), str(tmp_path / "sessions"))
    _, base, s = app.create_session_ephemeral("demo")
    _, _, other = app.create_session_ephemeral("demo")

    def evaluate(session, **overrides):
        return app.resolve_effective_config(base, session, overrides)["value"]

    assert evaluate(s) == evaluate(s, other=True) == 2
    before = len(calls.read_text().splitlines())
    assert evaluate(s, count=3) == evaluate(s, count=3) == 3
    assert evaluate(other, count=3) == 3
    helper.write_text(
        source.replace("return config['count']", "return config['count'] + 10")
    )
    assert evaluate(s, count=3) == 13
    assert len(calls.read_text().splitlines()) == before + 3
    changed = {
        **base,
        "value": {"$code": 'CONFIG["count"] * 10', "memoize_on": ["count"]},
    }
    assert app.resolve_effective_config(changed, s, {"count": 3})["value"] == 30


def test_unused_or_masked_helpers_do_not_run_and_inputs_do_not_depend_on_order(
    tmp_path,
):
    helper = tmp_path / "helper.py"
    helper.write_text('raise RuntimeError("never load")')
    cfg = {
        "a": {"$code": "1 + 1"},
        "b": {"$code": 'isinstance(CONFIG["a"], dict)'},
        "$runtime": {"unused": str(helper)},
        "masked": {"$code": "unused.run()"},
    }
    assert resolve_request_config(cfg, {"masked": False}) == {
        "a": 2,
        "b": True,
        "masked": False,
    }
    assert (
        resolve_request_config(dict(reversed(list(cfg.items()))), {"masked": None})["b"]
        is True
    )


@pytest.mark.parametrize(
    "definition",
    [
        {"runtime_code": "untrusted.py"},
        {"variables": {"TEXT": {"code": "untrusted.py"}}},
        {"variables": {"TEXT": {"inline_code": "42"}}},
        {
            "variables": {
                "TEXT": {"text": "test", "condition": {"code": "untrusted.py"}}
            }
        },
        {"variables": {"TEXT": {"runtime_code": "untrusted.py", "text": "hello"}}},
    ],
)
def test_legacy_script_fields_require_static_declarations(tmp_path, definition):
    path = _document(tmp_path, {"system_message": {"template": "Hi {{TEXT}}"}})
    app = AgentApplication(str(path), str(tmp_path / "sessions"))
    _, base, s = app.create_session("demo")
    update = {"system_message": definition}
    with pytest.raises(ValueError, match="system_message"):
        app.patch_session_settings(s.session_id, update)
    assert app.get_session_settings(s.session_id) == {}
    with pytest.raises(ValueError, match="system_message"):
        app.resolve_effective_config(base, s, update)
    with pytest.raises(ValueError, match="system_message"):
        resolve_request_config(
            {"system_message": {"$code": "CONFIG['dynamic']"}}, {"dynamic": definition}
        )
    assert resolve_request_config(update, {})["system_message"] == definition


def test_override_and_mask_do_not_execute_helpers(tmp_path):
    marker = tmp_path / "unexpected"
    helper = tmp_path / "sentinel.py"
    helper.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).touch()\nVALUE = 1"
    )
    path = _document(
        tmp_path,
        {"$runtime": {"m": str(helper)}, "data": {"$code": "m.VALUE"}, "safe": "ok"},
    )
    app = AgentApplication(str(path), str(tmp_path / "sessions"))
    _, base, s = app.create_session_ephemeral("demo", overrides={"data": None})
    assert not marker.exists()
    supplied = {
        "data": {"$code": "m.VALUE"},
        "system_message": {"template": "{{X}}", "variables": {"X": "literal"}},
    }
    assert app.resolve_effective_config(base, s, supplied)["data"] == supplied["data"]
    assert not marker.exists()


@pytest.mark.parametrize(
    "field", ["model", "provider", "enabled_plugins", "selector_key"]
)
def test_runtime_values_cannot_supply_bootstrap_or_selectors(field):
    with pytest.raises(ValueError, match=field):
        resolve_request_config(
            {
                field: {"$code": "'example'"},
                "nested": {"$variants": [{"$when": {"selector_key": "x"}, "y": 1}]},
            },
            None,
        )


def test_native_schema_and_file_data_are_never_reinterpreted(tmp_path):
    body = {"$code": "1/0"}
    native = [
        {
            "name": "Example",
            "input_schema": {"properties": {"$code": {"type": "number"}}},
        }
    ]
    path = tmp_path / "text.md"
    path.write_text("${env:LABEL} {{VALUE}}")
    file = _document(
        tmp_path,
        {
            "tools": native,
            "request_options": {"extra_body": {"tools": native}},
            "literal": {"$raw": body},
            "source": "${file:" + str(path) + "}",
            "result": {"$code": "{'$code': '1/0'}"},
        },
    )
    loaded, errors, _ = load_resolved_config(file, env={"LABEL": "unwanted"})
    assert not errors
    resolved = resolve_request_config(build_agent_config(loaded, "demo"), {})
    assert resolved["literal"] == resolved["result"] == body
    assert resolved["source"] == "${env:LABEL} {{VALUE}}"
    assert (
        resolved["tools"]
        == resolved["request_options"]["extra_body"]["tools"]
        == native
    )


def test_cache_empty_dependencies_and_sibling_inputs_are_isolated(tmp_path):
    from agent_app.config_runtime import RuntimeValueCache

    cache = RuntimeValueCache(capacity=2)
    base = {
        "stamp": {"$code": "__import__('uuid').uuid4().hex", "memoize_on": []},
        "data": {"$code": 'CONFIG.get("item", 0)', "memoize_on": ["item"]},
    }

    def resolve(agent="agent", session="first", **inputs):
        return resolve_request_config(base, inputs, cache=cache, scope=(agent, session))

    first = resolve()
    assert first["stamp"] == resolve(unrelated=True)["stamp"]
    assert first["data"] == 0 and resolve(item=None)["data"] is None
    assert resolve(agent="other")["stamp"] != first["stamp"]
    assert resolve(session="second")["stamp"] != first["stamp"]
    assert resolve()["stamp"] != first["stamp"]


def test_shared_namespace_initialized_once_per_resolution(tmp_path):
    helper = tmp_path / "helper.py"
    helper.write_text("import uuid\nVALUE=uuid.uuid4().hex\n")
    base = {
        "$runtime": {"first": str(helper), "second": str(helper)},
        "a": {"$code": "first.VALUE"},
        "b": {"$code": "second.VALUE"},
    }
    result = resolve_request_config(base, None)
    assert result["a"] == result["b"]
    assert resolve_request_config(base, None)["a"] != result["a"]


def test_old_session_with_script_override_can_be_read_and_reset(tmp_path):
    path = _document(tmp_path, {"system_message": "Trusted"})
    app = AgentApplication(str(path), str(tmp_path / "sessions"))
    _, _, session = app.create_session("demo")
    # Model a session persisted by a version predating the trusted-source checks.
    stored = tmp_path / "sessions" / f"{session.session_id}.json"
    data = json.loads(stored.read_text())
    legacy = {"runtime_code": "never-load.py"}
    data["metadata"]["overrides"] = {"system_message": legacy}
    stored.write_text(json.dumps(data))
    assert app.get_session_settings(session.session_id)["system_message"] == legacy
    with pytest.raises(ValueError, match="system_message"):
        app.load_session(session.session_id)
    app.delete_session_setting(session.session_id, "system_message")
    assert app.get_session_settings(session.session_id) == {}
    _, base, current = app.load_session(session.session_id)
    assert app.resolve_effective_config(base, current)["system_message"] == "Trusted"


def test_concurrent_sessions_get_fresh_namespaces(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from agent_app.config_runtime import RuntimeValueCache

    helper = tmp_path / "helpers.py"
    helper.write_text("def value():\n    return CONFIG['count']\n")
    base = {
        "$runtime": {"helpers": str(helper)},
        "label": {"$code": "helpers.value()", "memoize_on": []},
    }
    cache = RuntimeValueCache()

    def resolve(index):
        return resolve_request_config(
            base, {"count": index}, cache=cache, scope=("agent", str(index))
        )["label"]

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(resolve, range(40))) == list(range(40))


def test_partial_overrides_preserve_trusted_siblings_and_mask_only_replaced_values():
    base = {
        "$merge": {"deep": ["options"]},
        "options": {
            "computed": {"$code": "CONFIG['options']['level'] * 2"},
            "masked": {"$code": "1/0"},
            "level": 1,
            "other": {"$raw": {"$code": "literal"}},
        },
        "total": {"$code": "CONFIG['options']['level'] + CONFIG['options']['extra']"},
    }
    data = {"$code": "1/0", "$template": "literal", "$variants": [{}], "$raw": 2}
    result = resolve_request_config(
        base,
        {"options": {"level": 5, "masked": None, **data}},
        session_overrides={"options": {"extra": 3, "payload": {"$code": "1/0"}}},
    )
    assert result == {
        "options": {
            "level": 5,
            "masked": None,
            "computed": 10,
            "other": {"$code": "literal"},
            "extra": 3,
            "payload": {"$code": "1/0"},
            **data,
        },
        "total": 8,
    }


def test_merge_keeps_trusted_nodes_atomic_and_memoizes_the_merged_input(tmp_path):
    path = _document(
        tmp_path,
        {
            "$merge": "deep",
            "options": {"first": 2, "second": 3},
            "product": {
                "$code": "CONFIG['options']['first'] * CONFIG['options']['second']",
                "memoize_on": ["options"],
            },
            "unused": {"$code": "1/0"},
            "native": {"$raw": {"$code": "1/0"}},
        },
    )
    app = AgentApplication(str(path), str(tmp_path / "sessions"))
    try:
        _, base, session = app.create_session("demo", overrides={"unused": None})
        for second in (4, 5, 4):
            effective = app.resolve_effective_config(
                base,
                session,
                {
                    "options": {"second": second},
                    "unused": {"safe": True},
                    "native": {"replaced": True},
                },
            )
            assert effective["product"] == 2 * second
            assert effective["unused"] == {"safe": True}
            assert effective["native"] == {"replaced": True}
    finally:
        app.close()
