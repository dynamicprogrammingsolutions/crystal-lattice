#!/usr/bin/env python3
# Copyright 2026 Dynamic Programming Solutions Kft.
# Licensed under the Apache License, Version 2.0. See ../../LICENSE.

"""Generate packaged schema baselines and maintained templates from captures."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / "investigation/fixtures/cli-requests/2.1.346"
OUTPUT = ROOT / "src/claude_tools/instruction_assets"


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    schemas = {}
    for profile in ("standard", "eager"):
        capture = json.loads((CAPTURE / profile / "claude-sonnet-5-5.json").read_text())
        for schema in capture["tools"]:
            if schema["name"] in {
                "Bash",
                "Read",
                "Write",
                "Edit",
                "Glob",
                "Grep",
                "TaskStop",
                "WebFetch",
                "WebSearch",
            }:
                schemas.setdefault(schema["name"], schema)
    (OUTPUT / "schemas.json").write_text(
        json.dumps(schemas, indent=2, sort_keys=True) + "\n"
    )
    for name, schema in schemas.items():
        text = schema["description"]
        if name == "Bash":
            lines = text.splitlines()
            cwd = next(line for line in lines if line.startswith("- `cd`"))
            commands = next(
                line for line in lines if line.startswith("- IMPORTANT: Avoid")
            )
            timeout = next(line for line in lines if line.startswith("- `timeout`"))
            background = next(
                line for line in lines if line.startswith("- `run_in_background`")
            )
            text = text.replace(cwd, "{{CWD_GUIDANCE}}").replace(
                commands, "{{CMD_GUIDANCE}}"
            )
            text = text.replace(timeout, "{{TIMEOUT_GUIDANCE}}").replace(
                background, "{{BACKGROUND_GUIDANCE}}"
            )
            before_git, git = text.split("# Git\n", 1)
            text = before_git + "{{OUTPUT_GUIDANCE}}\n\n{{GIT_GUIDANCE}}"
            (OUTPUT / "bash-commands-sonnet.md").write_text(commands + "\n")
            (OUTPUT / "bash-git.md").write_text("# Git\n" + git.strip() + "\n")
        elif name == "Read":
            lines = text.splitlines()
            text = "\n".join(
                "{{IMAGE_GUIDANCE}}" if line.startswith("- Reads images") else line
                for line in lines
            )
            text += "\n{{SIZE_GUIDANCE}}"
        elif name == "WebFetch":
            text += "\n{{PAGINATION_GUIDANCE}}"
        elif name == "WebSearch":
            text = text.replace(" US-only.", "")
            text = text.replace(
                "The current month is (provided in the conversation below)",
                "The current month is {{CURRENT_MONTH}}",
            )
        elif name == "Glob":
            text = "\n".join(
                line
                for line in text.splitlines()
                if "Agent tool" not in line and "Explore agent" not in line
            )
            text = text.replace("oldest first", "newest first")
        elif name == "Grep":
            text = text.replace(
                "results integrate with the permission UI and file links",
                "results have structured file and line information",
            )
        filename = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
        (OUTPUT / f"{filename}.md").write_text(text.rstrip() + "\n")
    public = ROOT / "tool_instructions"
    public.mkdir(exist_ok=True)
    for path in OUTPUT.glob("*.md"):
        (public / path.name).write_text(path.read_text())
    prompts = {}
    for model in ("sonnet", "opus", "haiku"):
        capture = json.loads(
            (CAPTURE / "standard" / f"claude-{model}-5-5.json").read_text()
        )
        prompts[model] = capture["system"][-1]["text"]
    directory = ROOT / "system_messages/claude/2.1.346"
    directory.mkdir(exist_ok=True)
    (directory / "harness-common.md").write_text(
        prompts["sonnet"].split("# Memory\n")[0].strip() + "\n"
    )
    context = prompts["sonnet"].split("# Context management\n")[1].strip()
    (directory / "context-management.md").write_text(
        "# Context management\n" + context + "\n"
    )
    for model in ("opus", "haiku"):
        model_context = prompts[model].split("# Context management\n")[1].strip()
        assert model_context.startswith(context)
        extra = re.sub(
            r"<total_tokens>.*?</total_tokens>",
            "",
            model_context[len(context) :],
            flags=re.DOTALL,
        ).strip()
        (directory / f"{model}-5.5-extra.md").write_text(extra + "\n")
    (directory / "model-catalog.md").write_text(
        " - Claude model IDs in the configured compatibility profile: Opus 5.5 "
        "('claude-opus-5-5'), Sonnet 5.5 ('claude-sonnet-5-5'), and Haiku 5.5 "
        "('claude-haiku-5-5'). Check the provider's model list when choosing a model.\n"
    )

    generate_profiles(directory, public)


def generate_profiles(directory: Path, public: Path) -> None:
    """Publish complete model files. Keep only independent options and actual values dynamic."""

    def read(path: Path) -> str:
        return path.read_text(encoding="utf-8").strip()

    commands = read(OUTPUT / "bash-commands-sonnet.md")
    cwd = "- {{CWD_BEHAVIOR}} {{CD_PREFERENCE}}"
    shell = (
        read(OUTPUT / "bash.md")
        .replace("{{CWD_GUIDANCE}}", cwd)
        .replace(
            "{{TIMEOUT_GUIDANCE}}",
            "- timeout is in milliseconds: default {{DEFAULT_TIMEOUT_MS}}, max {{MAX_TIMEOUT_MS}} for a foreground command.",
        )
        .replace(
            "{{BACKGROUND_GUIDANCE}}",
            "- run_in_background starts a managed background command. Use Read on its output path. Use TaskStop to stop it. Foreground timeout does not limit its lifetime.",
        )
        .replace(
            "{{OUTPUT_GUIDANCE}}",
            "- Command output is limited to {{MAX_OUTPUT_CHARS}} characters, retaining its beginning and end when truncated.",
        )
        .replace("{{GIT_GUIDANCE}}", read(OUTPUT / "bash-git.md"))
    )
    usage = read(directory.parent / "tool-usage-template.md").replace(
        "{{CWD_GUIDANCE}}", cwd
    )
    for profile in ("sonnet", "opus", "haiku"):
        command_text = "" if profile == "opus" else commands
        if profile != "haiku":
            text = shell.replace("{{CMD_GUIDANCE}}", command_text)
            (public / f"bash-{profile}.md").write_text(text + "\n", encoding="utf-8")
        parts = [
            read(directory / "harness-common.md"),
            usage.replace("{{CMD_GUIDANCE}}", command_text),
            read(directory.parent / "memory.md"),
            read(directory / "context-management.md"),
        ]
        if profile != "sonnet":
            parts.append(read(directory / f"{profile}-5.5-extra.md"))
        (directory / f"system-{profile}.md").write_text(
            "\n\n".join(parts) + "\n", encoding="utf-8"
        )

    read_text = read(OUTPUT / "read.md").replace(
        "{{IMAGE_GUIDANCE}}", "{{IMAGE_SUPPORT}}"
    )
    read_text = read_text.replace(
        "{{SIZE_GUIDANCE}}",
        "- Unrestricted full reads above 256KB require allow_large: true. Larger reads are bounded by max_file_size ({{MAX_FILE_BYTES}} bytes).",
    )
    (public / "read.md").write_text(read_text + "\n", encoding="utf-8")
    fetch = read(OUTPUT / "web_fetch.md").replace(
        "{{PAGINATION_GUIDANCE}}",
        "- offset is a character position in extracted page text. Each call processes up to {{PAGE_CHARS}} characters and reports the next offset when more remains.",
    )
    (public / "web_fetch.md").write_text(fetch + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
