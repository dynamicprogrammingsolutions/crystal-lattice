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

# Upstream commit 219674a394f68f29af6b2a10225c5bd176c9b74c (2026-12-11,
# #67276 "Add GPT-6.3 Astra to the Codex model catalogs") introduced
# gpt-6.3-astra and its template, so the dated files carry 20261211.
DEC_2026_DATE = "20261211"
MODEL = "gpt-6.3-astra"
GPT_63_ASTRA_TEMPLATE_SHA256 = (
    "6e6fec53f844610a8e2283eb363f6796ac96ae04a6ac9cdbaab04edc1b968655"
)
GPT_63_ASTRA_PERSISTENT_SHA256 = (
    "f13237bcc5af66c6bd936b34c06238ff5e984139a71b9fc16f19a104a93af829"
)
# The shared persistent-mode block carried by gpt-6-astra / gpt-6-sol /
# gpt-6-luna / gpt-6.1-sol / gpt-6.1-terra; gpt-6.3-astra ships its own.
GPT_6_SHARED_PERSISTENT_SHA256 = (
    "30747e79e50efb64f91cfff3d5ef1882e347081e81448918d5f7d5358e98c523"
)
GPT_6_DISTINCTIVE_SUBSTRING = "You are Codex, an agent based on GPT-6"
GPT_6_CONNECTOR_PLACEHOLDER = "app://{{connector_id}}"
GPT_63_PLUGIN_PLACEHOLDER = "plugin://{{plugin_id}}"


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


def _asset(name: str) -> Path:
    return CODEX_DIR / MODEL / name


def test_gpt_63_astra_selects_dated_instruction_assets() -> None:
    text = _instruction_text(MODEL)
    expected = _asset(f"instructions_default.{DEC_2026_DATE}.md").read_text(
        encoding="utf-8"
    )
    assert text == expected


def test_openai_prefixed_gpt_63_astra_selects_correctly() -> None:
    text = _instruction_text(f"openai/{MODEL}")
    expected = _asset(f"instructions_default.{DEC_2026_DATE}.md").read_text(
        encoding="utf-8"
    )
    assert text == expected


def test_bare_gpt_63_alias_does_not_select_new_template() -> None:
    fallback = (CODEX_DIR / "gpt-5" / "instructions_default.md").read_text(
        encoding="utf-8"
    )
    family = _asset(f"instructions_default.{DEC_2026_DATE}.md").read_text(
        encoding="utf-8"
    )
    for alias in ("gpt-6.3", "gpt-6.3-astra-alias"):
        text = _instruction_text(alias)
        assert text != family, alias
        assert text == fallback, alias


def test_personality_selection_resolves_to_same_template() -> None:
    default_text = _instruction_text(MODEL, "default")
    friendly_text = _instruction_text(MODEL, "friendly")
    pragmatic_text = _instruction_text(MODEL, "pragmatic")
    none_text = _instruction_text(MODEL, None)
    assert default_text == friendly_text == pragmatic_text == none_text


def test_config_row_has_no_personality_field_and_points_at_dated_file() -> None:
    raw_config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw_rows = raw_config["mixins"]["codex_developer_message"][
        "codex_developer_messages"
    ]
    row = next(
        (
            r
            for r in raw_rows
            if r.get("model_regex")
            == rf"^(openai/)?{MODEL.replace('.', chr(92) + '.')}$"
        ),
        None,
    )
    assert row is not None, f"{MODEL} config row missing"
    assert "personality" not in row
    assert f"instructions_default.{DEC_2026_DATE}.md" in row["text"]


def test_gpt_63_astra_row_precedes_gpt_62_sol_row() -> None:
    rows = _load_codex_rows()

    def index_of(model: str) -> int:
        escaped = model.replace(".", r"\.")
        return next(
            i
            for i, r in enumerate(rows)
            if r.get("model_regex") == rf"^(openai/)?{escaped}$"
        )

    assert index_of(MODEL) < index_of("gpt-6.2-sol")


def test_gpt_63_astra_template_matches_upstream_hash() -> None:
    template_sha = _file_sha256(
        _asset(f"model_messages.instructions_template.{DEC_2026_DATE}.md")
    )
    assert template_sha == GPT_63_ASTRA_TEMPLATE_SHA256
    # gpt-6.3-astra has its own template: it is neither the GPT-6.2 template
    # nor the gpt-6-astra / gpt-6.1-terra template.
    assert template_sha != _file_sha256(
        CODEX_DIR / "gpt-6.2-astra" / "model_messages.instructions_template.20261117.md"
    )
    assert template_sha != _file_sha256(
        CODEX_DIR / "gpt-6-astra" / "model_messages.instructions_template.20261117.md"
    )


def test_instructions_default_is_byte_identical_to_raw_template() -> None:
    effective = _asset(f"instructions_default.{DEC_2026_DATE}.md").read_bytes()
    template = _asset(
        f"model_messages.instructions_template.{DEC_2026_DATE}.md"
    ).read_bytes()
    assert effective == template


def test_instructions_variables_are_empty() -> None:
    variables = json.loads(
        _asset(f"model_messages.instructions_variables.{DEC_2026_DATE}.json").read_text(
            encoding="utf-8"
        )
    )
    assert variables == {}


def test_gpt_63_astra_persistent_instructions_are_its_own_block() -> None:
    persistent_sha = _file_sha256(
        _asset(f"model_messages.persistent_instructions.{DEC_2026_DATE}.md")
    )
    assert persistent_sha == GPT_63_ASTRA_PERSISTENT_SHA256
    assert persistent_sha != GPT_6_SHARED_PERSISTENT_SHA256


def test_compiled_instructions_contain_distinctive_gpt_6_substring() -> None:
    text = _instruction_text(MODEL)
    assert GPT_6_DISTINCTIVE_SUBSTRING in text


def test_connector_and_plugin_placeholders_are_kept_verbatim() -> None:
    text = _instruction_text(MODEL)
    assert GPT_6_CONNECTOR_PLACEHOLDER in text
    assert GPT_63_PLUGIN_PLACEHOLDER in text


def test_reference_copies_match_assets() -> None:
    ref_dir = REFERENCE_CODEX_DIR / MODEL
    for name in (
        f"instructions_default.{DEC_2026_DATE}.md",
        f"model_messages.instructions_template.{DEC_2026_DATE}.md",
        f"model_messages.instructions_variables.{DEC_2026_DATE}.json",
        f"model_messages.persistent_instructions.{DEC_2026_DATE}.md",
    ):
        asset_bytes = (CODEX_DIR / MODEL / name).read_bytes()
        ref_bytes = (ref_dir / name).read_bytes()
        assert asset_bytes == ref_bytes, name
