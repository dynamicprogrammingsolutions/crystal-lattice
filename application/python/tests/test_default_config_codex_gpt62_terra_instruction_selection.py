from __future__ import annotations

import hashlib
import json
import runpy
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
APP_PY = ROOT / "application/python"
if str(APP_PY) not in sys.path:
    sys.path.insert(0, str(APP_PY))
CORE_PY = ROOT / "core/python"
if str(CORE_PY) not in sys.path:
    sys.path.insert(0, str(CORE_PY))

from agent_app.config import (  # noqa: E402
    build_config_resolution_env,
    resolve_placeholders,
)

CONFIG_PATH = (
    ROOT
    / "application"
    / "python"
    / "agent_terminal_app"
    / "default_config"
    / "config.json"
)
CODEX_DIR = (
    ROOT / "application" / "python" / "agent_terminal_app" / "default_config" / "codex"
)
REFERENCE_CODEX_DIR = (
    ROOT
    / "application"
    / "python"
    / "agent_terminal_app"
    / "default_config"
    / "system_messages"
    / "reference"
    / "default-system-instructions"
    / "codex"
)
HELPER_PATH = (
    ROOT
    / "application"
    / "python"
    / "agent_terminal_app"
    / "default_config"
    / "system_messages"
    / "helpers"
    / "select_codex_developer_message.py"
)

# Upstream commit 586bd4b891fab95ad3abf9ff57e38746c63d7499 (2026-11-21).
# gpt-6.2-sol and gpt-6.2-astra were introduced 2026-11-17 by 6c0cee502d21
# (#62106) sharing one template; gpt-6.1-terra was introduced 2026-10-26 by
# 126a0ee92ed2 (#57293) and its template was updated to the astra-identical
# content in the same 2026-11-17 commit, so all dated files carry 20261117.
NOV_2026_DATE = "20261117"
NEW_MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.1-terra")
GPT_62_TEMPLATE_SHA256 = (
    "aa47d2dee261594c4944241b646088730d74d87afa4da8d2da0554540a5e7623"
)
GPT_61_TERRA_TEMPLATE_SHA256 = (
    "4ddce5803b638f01342f657002289d1307634c677df840eeefdd4bc5b451276d"
)
GPT_6_PERSISTENT_SHA256 = (
    "30747e79e50efb64f91cfff3d5ef1882e347081e81448918d5f7d5358e98c523"
)
GPT_6_DISTINCTIVE_SUBSTRING = "You are Codex, an agent based on GPT-6"
GPT_6_CONNECTOR_PLACEHOLDER = "app://{{connector_id}}"


def _load_codex_rows() -> list[dict]:
    raw_config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    resolution_env = build_config_resolution_env(CONFIG_PATH)
    resolution_env["CONFIG_DIR"] = str(CONFIG_PATH.parent.resolve())
    resolved_config, _errors = resolve_placeholders(raw_config, env=resolution_env)
    return resolved_config["mixins"]["codex_developer_message"][
        "codex_developer_messages"
    ]


def _run_helper(model: str, personality: str | None) -> str:
    rows = _load_codex_rows()
    config: dict = {"codex_developer_messages": rows, "model": model}
    if personality is not None:
        config["codex_personality"] = personality
    namespace = runpy.run_path(str(HELPER_PATH), init_globals={"CONFIG": config})
    return namespace["select_codex_developer_message"]()


def _instruction_text(model: str, personality: str | None = None) -> str:
    return _run_helper(model, personality)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _asset(model: str, name: str) -> Path:
    return CODEX_DIR / model / name


def test_new_models_select_dated_instruction_assets() -> None:
    for model in NEW_MODELS:
        text = _instruction_text(model)
        expected = _asset(model, f"instructions_default.{NOV_2026_DATE}.md").read_text(
            encoding="utf-8"
        )
        assert text == expected, model


def test_openai_prefixed_new_model_ids_select_correctly() -> None:
    for model in NEW_MODELS:
        text = _instruction_text(f"openai/{model}")
        expected = _asset(model, f"instructions_default.{NOV_2026_DATE}.md").read_text(
            encoding="utf-8"
        )
        assert text == expected, model


def test_bare_gpt_62_and_gpt_61_aliases_do_not_select_new_templates() -> None:
    fallback = (CODEX_DIR / "gpt-5" / "instructions_default.md").read_text(
        encoding="utf-8"
    )
    for alias in ("gpt-6.2", "gpt-6.2-sol-alias", "gpt-6.1"):
        text = _instruction_text(alias)
        for model in NEW_MODELS:
            family = _asset(
                model, f"instructions_default.{NOV_2026_DATE}.md"
            ).read_text(encoding="utf-8")
            assert text != family, (alias, model)
        assert text == fallback, alias


def test_personality_selection_resolves_to_same_template() -> None:
    for model in NEW_MODELS:
        default_text = _instruction_text(model, "default")
        friendly_text = _instruction_text(model, "friendly")
        pragmatic_text = _instruction_text(model, "pragmatic")
        none_text = _instruction_text(model, None)
        assert default_text == friendly_text == pragmatic_text == none_text, model


def test_config_rows_have_no_personality_field_and_point_at_dated_files() -> None:
    raw_config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw_rows = raw_config["mixins"]["codex_developer_message"][
        "codex_developer_messages"
    ]
    for model in NEW_MODELS:
        row = next(
            (
                r
                for r in raw_rows
                if r.get("model_regex")
                == rf"^(openai/)?{model.replace('.', chr(92) + '.')}$"
            ),
            None,
        )
        assert row is not None, f"{model} config row missing"
        assert "personality" not in row, model
        assert f"instructions_default.{NOV_2026_DATE}.md" in row["text"], model


def test_gpt_62_family_shares_one_template_upstream() -> None:
    sol_sha = _file_sha256(
        _asset(
            "gpt-6.2-sol", f"model_messages.instructions_template.{NOV_2026_DATE}.md"
        )
    )
    astra_sha = _file_sha256(
        _asset(
            "gpt-6.2-astra", f"model_messages.instructions_template.{NOV_2026_DATE}.md"
        )
    )
    assert sol_sha == astra_sha == GPT_62_TEMPLATE_SHA256


def test_gpt_61_terra_template_is_byte_identical_to_gpt_6_astra() -> None:
    terra_sha = _file_sha256(
        _asset(
            "gpt-6.1-terra",
            f"model_messages.instructions_template.{NOV_2026_DATE}.md",
        )
    )
    astra_sha = _file_sha256(
        _asset(
            "gpt-6-astra", f"model_messages.instructions_template.{NOV_2026_DATE}.md"
        )
    )
    assert terra_sha == GPT_61_TERRA_TEMPLATE_SHA256
    assert terra_sha == astra_sha


def test_instructions_default_is_byte_identical_to_raw_template() -> None:
    for model in NEW_MODELS:
        effective = _asset(model, f"instructions_default.{NOV_2026_DATE}.md").read_text(
            encoding="utf-8"
        )
        template = _asset(
            model, f"model_messages.instructions_template.{NOV_2026_DATE}.md"
        ).read_text(encoding="utf-8")
        assert effective == template, model


def test_instructions_variables_are_empty() -> None:
    for model in NEW_MODELS:
        variables = json.loads(
            _asset(
                model,
                f"model_messages.instructions_variables.{NOV_2026_DATE}.json",
            ).read_text(encoding="utf-8")
        )
        assert variables == {}, model


def test_gpt_62_models_have_no_persistent_instructions_upstream() -> None:
    for model in ("gpt-6.2-sol", "gpt-6.2-astra"):
        assert not list(_asset(model, "").parent.glob("*.persistent_instructions.*"))


def test_gpt_61_terra_persistent_instructions_match_shared_block() -> None:
    persistent_sha = _file_sha256(
        _asset(
            "gpt-6.1-terra",
            f"model_messages.persistent_instructions.{NOV_2026_DATE}.md",
        )
    )
    assert persistent_sha == GPT_6_PERSISTENT_SHA256


def test_compiled_instructions_contain_distinctive_gpt_6_substring() -> None:
    for model in NEW_MODELS:
        text = _instruction_text(model)
        assert GPT_6_DISTINCTIVE_SUBSTRING in text, model


def test_connector_id_placeholder_is_kept_verbatim() -> None:
    for model in NEW_MODELS:
        text = _instruction_text(model)
        assert GPT_6_CONNECTOR_PLACEHOLDER in text, model


def test_reference_copies_match_assets() -> None:
    for model in NEW_MODELS:
        ref_dir = REFERENCE_CODEX_DIR / model
        names = [
            f"instructions_default.{NOV_2026_DATE}.md",
            f"model_messages.instructions_template.{NOV_2026_DATE}.md",
            f"model_messages.instructions_variables.{NOV_2026_DATE}.json",
        ]
        if model == "gpt-6.1-terra":
            names.append(f"model_messages.persistent_instructions.{NOV_2026_DATE}.md")
        for name in names:
            asset_bytes = (CODEX_DIR / model / name).read_bytes()
            ref_bytes = (ref_dir / name).read_bytes()
            assert asset_bytes == ref_bytes, (model, name)


def test_new_model_rows_precede_gpt_61_sol_row() -> None:
    rows = _load_codex_rows()

    def index_of(model: str) -> int:
        escaped = model.replace(".", r"\.")
        return next(
            i
            for i, r in enumerate(rows)
            if r.get("model_regex") == rf"^(openai/)?{escaped}$"
        )

    for model in NEW_MODELS:
        assert index_of(model) < index_of("gpt-6.1-sol"), model
