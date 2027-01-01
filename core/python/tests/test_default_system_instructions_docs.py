from __future__ import annotations

import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
RUNTIME_SYSTEM_MESSAGES_ROOT = (
    REPO_ROOT / "application" / "python" / "agent_terminal_app" / "system_messages"
)
DEFAULT_CONFIG_ROOT = (
    REPO_ROOT / "application" / "python" / "agent_terminal_app" / "default_config"
)
VENDOR_SOURCES_PAGE = (
    REPO_ROOT
    / "plugins"
    / "feature-system-message"
    / "docs"
    / "development"
    / "vendor-system-messages.md"
)


def test_codex_assets_live_under_the_default_config_without_a_reference_copy() -> None:
    """The Codex instructions the tool sends are the assets under
    ``default_config/codex``; the reference copy that was kept beside them
    until 2026-12-30 was a hand-maintained duplicate (it had drifted), and
    the vendors' reconstruction kits were research material. Both are gone;
    the completion notes of the release-by-commit task say how to restore
    them from git."""

    codex = DEFAULT_CONFIG_ROOT / "codex"
    assert (codex / "README.md").is_file()
    assert (codex / "gpt-5.4" / "instructions_default.md").is_file()
    assert not (DEFAULT_CONFIG_ROOT / "system_messages" / "reference").exists()
    assert not (REPO_ROOT / "docs" / "codex-default-instructions").exists()
    assert not (REPO_ROOT / "docs" / "default-system-instructions").exists()


def test_the_vendors_sources_are_named_in_the_system_message_plugin_docs() -> None:
    """What the reconstruction kits said about where the Gemini, Qwen, Grok
    and Kimi templates come from is kept on one page of the system message
    plugin: every path into a vendor's repository names the repository, and
    no path of a machine is in it."""

    text = VENDOR_SOURCES_PAGE.read_text(encoding="utf-8")
    for repository in (
        "https://github.com/google-gemini/gemini-cli",
        "https://github.com/QwenLM/qwen-code",
        "https://github.com/superagent-ai/grok-cli",
        "https://github.com/MoonshotAI/kimi-cli",
    ):
        assert repository in text, repository
    assert "/Users/" not in text and "/home/" not in text
    assert "../kimi-cli" not in text


def test_runtime_system_message_templates_exist() -> None:
    assert RUNTIME_SYSTEM_MESSAGES_ROOT.is_dir()

    expected_files = {
        "gemini/template.md",
        "gemini/preamble.md",
        "gemini/core-mandates.md",
        "gemini/workflow-section.md",
        "gemini/operational-guidelines.md",
        "gemini/git-section.md",
        "qwen/template.md",
        "qwen/introduction-and-core-mandates.md",
        "qwen/primary-workflows.md",
        "qwen/operational-guidelines.md",
        "qwen/git-section.md",
        "grok/template.md",
        "grok/introduction.md",
        "grok/available-tools-section.md",
        "grok/tool-usage-rules.md",
        "grok/response-guidelines.md",
        "claude/template.md",
        "claude/introduction.md",
        "claude/workflow.md",
        "claude/tool-usage.md",
        "claude/tone-and-style.md",
        "claude/memory.md",
        "claude/context-management.md",
        "kimi/template.md",
        "kimi/introduction.md",
        "kimi/prompt-and-tool-use.md",
        "kimi/general-guidelines-for-coding.md",
        "kimi/general-guidelines-for-research-and-data-processing.md",
        "kimi/ultimate-reminders.md",
        "helpers/claude_runtime.py",
        "helpers/codex_runtime.py",
        "helpers/runtime.py",
        "helpers/tasks_ui.py",
        "helpers/render_agents_context_section.py",
        "helpers/render_claude_environment_section.py",
        "helpers/render_codex_project_instructions.py",
        "helpers/render_codex_environment_context.py",
        "helpers/render_kimi_working_environment_section.py",
        "helpers/render_kimi_project_information_section.py",
    }

    for relative_path in expected_files:
        assert (RUNTIME_SYSTEM_MESSAGES_ROOT / relative_path).is_file(), relative_path


def test_runtime_templates_and_portable_default_config_omit_deliberately_empty_placeholders() -> (
    None
):
    runtime_templates = {
        "gemini/template.md": {
            "{{AVAILABLE_SUBAGENTS_SECTION}}",
            "{{AVAILABLE_SKILLS_SECTION}}",
            "{{HOOK_CONTEXT_SECTION}}",
            "{{YOLO_SECTION}}",
            "{{SANDBOX_SECTION}}",
        },
        "qwen/template.md": {
            "{{TASK_MANAGEMENT}}",
            "{{SANDBOX_SECTION}}",
            "{{MODEL_TOOL_CALL_EXAMPLES}}",
            "{{USER_MEMORY_SUFFIX}}",
        },
        "grok/template.md": {
            "{{CUSTOM_INSTRUCTIONS_SECTION}}",
            "{{WEB_AND_REALTIME_CAPABILITIES_SECTION}}",
        },
        "kimi/template.md": {
            "{{SKILLS_SECTION}}",
            "{{PLAN_MODE_SECTION}}",
            "{{ADDITIONAL_DIRECTORIES_SECTION}}",
        },
    }

    for relative_path, removed_markers in runtime_templates.items():
        template_text = (RUNTIME_SYSTEM_MESSAGES_ROOT / relative_path).read_text(
            encoding="utf-8"
        )
        for marker in removed_markers:
            assert marker not in template_text, (relative_path, marker)

    portable_config_path = DEFAULT_CONFIG_ROOT / "config.json"
    portable_config = json.loads(portable_config_path.read_text(encoding="utf-8"))

    removed_variable_keys = {
        "gemini": {
            "AVAILABLE_SUBAGENTS_SECTION",
            "AVAILABLE_SKILLS_SECTION",
            "HOOK_CONTEXT_SECTION",
            "YOLO_SECTION",
            "SANDBOX_SECTION",
        },
        "qwen": {
            "TASK_MANAGEMENT",
            "SANDBOX_SECTION",
            "MODEL_TOOL_CALL_EXAMPLES",
            "USER_MEMORY_SUFFIX",
        },
        "grok": {
            "CUSTOM_INSTRUCTIONS_SECTION",
            "WEB_AND_REALTIME_CAPABILITIES_SECTION",
        },
        "kimi": {
            "SKILLS_SECTION",
            "PLAN_MODE_SECTION",
            "ADDITIONAL_DIRECTORIES_SECTION",
        },
    }

    for agent_id, removed_keys in removed_variable_keys.items():
        mixin_ref = portable_config["agents"][agent_id]["mixin_refs"][0]
        variables = portable_config["mixins"][mixin_ref]["system_message"]["variables"]
        for key in removed_keys:
            assert key not in variables, (agent_id, key)


def test_portable_default_config_is_self_contained() -> None:
    config_path = DEFAULT_CONFIG_ROOT / "config.json"
    assert config_path.is_file()
    assert (DEFAULT_CONFIG_ROOT / "system_messages").is_dir()
    assert (DEFAULT_CONFIG_ROOT / "codex").is_dir()
    claude_plugin_root = REPO_ROOT / "plugins" / "claude-tools"
    assert claude_plugin_root.is_dir()

    config = json.loads(config_path.read_text(encoding="utf-8"))
    cloud_agent = config["application"]["cloud_agent"]
    for old_key in (
        "local_transfer_script",
        "cloud_setup_script",
        "cloud_export_script",
        "local_apply_script",
    ):
        assert old_key not in cloud_agent
    assert cloud_agent["project_config_path"] == (
        "${env:WORKING_DIR}/.cloud-agent/cloud-agent.json"
    )

    codex_rows = config["mixins"]["codex_developer_message"]["codex_developer_messages"]

    for row in codex_rows:
        text = row["text"]
        assert text.startswith("${file:${env:CONFIG_DIR}/codex/")
        assert "../../../docs/" not in text

        relative_path = text[len("${file:${env:CONFIG_DIR}/") : -1]
        assert (DEFAULT_CONFIG_ROOT / relative_path).is_file(), relative_path

    helper_paths = [
        "system_messages/helpers/runtime.py",
        "system_messages/helpers/tasks_ui.py",
        "system_messages/helpers/claude_runtime.py",
        "system_messages/helpers/codex_runtime.py",
        "system_messages/helpers/render_agents_context_section.py",
        "system_messages/helpers/render_claude_environment_section.py",
        "system_messages/helpers/render_codex_project_instructions.py",
        "system_messages/helpers/render_codex_environment_context.py",
        "system_messages/helpers/render_kimi_working_environment_section.py",
        "system_messages/helpers/render_kimi_project_information_section.py",
        "system_messages/helpers/select_codex_developer_message.py",
        "TASKS_v5.md",
        "TASKS_v6.md",
        "CLAUDE_CODE_DEFAULT.md",
        "system_messages/codex/template.md",
        "system_messages/gemini/template.md",
        "system_messages/qwen/template.md",
        "system_messages/grok/template.md",
        "system_messages/kimi/template.md",
        "system_messages/kimi/introduction.md",
        "system_messages/kimi/prompt-and-tool-use.md",
        "system_messages/kimi/general-guidelines-for-coding.md",
        "system_messages/kimi/general-guidelines-for-research-and-data-processing.md",
        "system_messages/kimi/ultimate-reminders.md",
        "cloud-agent/profiles/transfer_up/working-tree-current-state/local_transfer_script",
        "cloud-agent/profiles/transfer_up/working-tree-current-state/cloud_setup_script",
        "cloud-agent/profiles/transfer_up/working-tree-current-state-branch/local_transfer_script",
        "cloud-agent/profiles/transfer_up/working-tree-current-state-branch/cloud_setup_script",
        "cloud-agent/profiles/transfer_up/clean-head/local_transfer_script",
        "cloud-agent/profiles/transfer_up/clean-head/cloud_setup_script",
        "cloud-agent/profiles/sync_down/branch-import/cloud_export_script",
        "cloud-agent/profiles/sync_down/branch-import/cloud_mark_synced_script",
        "cloud-agent/profiles/sync_down/branch-import/local_apply_script",
        "cloud-agent/profiles/sync_down/working-tree-patch/cloud_export_script",
        "cloud-agent/profiles/sync_down/working-tree-patch/cloud_mark_synced_script",
        "cloud-agent/profiles/sync_down/working-tree-patch/local_apply_script",
    ]

    for relative_path in helper_paths:
        assert (DEFAULT_CONFIG_ROOT / relative_path).is_file(), relative_path

    claude = config["mixins"]["claude_system_message"]
    template = claude["system_message"]["template"]
    assert template == "${file:${env:CONFIG_DIR}/system_messages/claude/template.md}"
    assert "{{CLAUDE_INSTRUCTIONS}}" in (DEFAULT_CONFIG_ROOT / "system_messages/claude/template.md").read_text()
    instructions = claude["system_message"]["variables"]["CLAUDE_INSTRUCTIONS"]
    model_files = [instructions["$template"]]
    for variant in instructions["$variants"]:
        selected = variant.get("$template")
        if selected:
            model_files.append(selected)
    assert len(set(model_files)) == 3
    for value in model_files:
        assert value.startswith("${file:${env:BUILTIN_PLUGINS}/claude-tools/system_messages/claude/")
        relative_path = value[len("${file:${env:BUILTIN_PLUGINS}/"):-1]
        assert (REPO_ROOT / "plugins" / relative_path).is_file(), relative_path

    cloud_author_variables = config["mixins"]["cloud_script_author_codex_message"][
        "system_message"
    ]["variables"]
    cloud_author_template = config["mixins"]["cloud_script_author_codex_message"][
        "system_message"
    ]["template"]
    assert "cloud-script-authoring.md" not in cloud_author_template
    assert "bundled authoring guide" in cloud_author_template
    assert "before your final response" in cloud_author_template.lower()
    assert "cheap syntax and JSON checks" in cloud_author_template
    assert "crystal-lattice validate-cloud" in cloud_author_template
    assert "Do not print secrets" in cloud_author_template
    authoring_path = cloud_author_variables["CLOUD_SCRIPT_AUTHORING_GUIDE_PATH"][
        "text"
    ]
    assert (
        authoring_path
        == "${env:BUILTIN_PLUGINS}/cloud-agent-app/docs/cloud-script-authoring.md"
    )
    relative_path = authoring_path[len("${env:BUILTIN_PLUGINS}/") :]
    assert (REPO_ROOT / "plugins" / relative_path).is_file(), relative_path
