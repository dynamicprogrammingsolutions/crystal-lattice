# Copyright 2026 Dynamic Programming Solutions Kft.
# Licensed under the Apache License, Version 2.0. See ../../LICENSE.

"""Config-selected instruction composition, shared by tools and config helpers."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib.resources import files
from typing import Any, Mapping


def instruction_asset(name: str) -> str:
    return (
        files("claude_tools")
        .joinpath("instruction_assets")
        .joinpath(name)
        .read_text(encoding="utf-8")
        .rstrip()
    )


def instruction_prefix(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


@lru_cache(maxsize=1)
def _schemas() -> dict[str, Any]:
    return json.loads(instruction_asset("schemas.json"))


def default_tool_schema(name: str) -> dict[str, Any]:
    """Return the immutable-by-convention Sonnet schema baseline."""
    return _schemas()[name]


def render_template(template: str, variables: Mapping[str, Any]) -> str:
    """Replace declared placeholders once; inserted text remains literal."""
    return re.sub(
        r"\{\{([A-Z][A-Z0-9_]*)\}\}",
        lambda match: str(variables[match[1]]) if match[1] in variables else match[0],
        template,
    )


_BASH_COMMAND_GUIDANCE = instruction_asset("bash-commands-sonnet.md")
_BASH_GIT_GUIDANCE = instruction_asset("bash-git.md")


def bash_instruction_values(config: Mapping[str, Any]) -> dict[str, str]:
    if config.get("bash_cwd_persistence", True):
        cwd = "The working directory persists between foreground commands; shell environment changes do not."
    else:
        cwd = "The working directory does not persist between commands; chain `cd dir && cmd` in a single Bash call."
    cwd += (
        " Prefer absolute paths; use cd when a command needs a particular directory."
        if config.get("bash_permissive_cd_guidance", False)
        else " Prefer absolute paths and avoid unnecessary cd."
    )
    timeout = int(config.get("shell_timeout_ms") or 120000)
    maximum = int(config.get("shell_max_timeout_ms") or 600000)
    values = {
        "CMD_GUIDANCE": _BASH_COMMAND_GUIDANCE,
        "CWD_GUIDANCE": "- " + cwd,
        "TIMEOUT_GUIDANCE": f"- timeout is in milliseconds: default {timeout}, max {maximum} for a foreground command.",
        "BACKGROUND_GUIDANCE": "- run_in_background starts a managed background command. Use Read on its output path; use TaskStop to stop it. Foreground timeout does not limit its lifetime.",
        "OUTPUT_GUIDANCE": f"- Command output is limited to {int(config.get('max_output_chars', 10000))} characters, retaining its beginning and end when truncated.",
        "GIT_GUIDANCE": _BASH_GIT_GUIDANCE,
    }
    return {
        key: str(config.get("bash_" + key.lower(), value))
        for key, value in values.items()
    }


def tool_instruction_values(name: str, config: Mapping[str, Any]) -> dict[str, str]:
    if name == "Bash":
        return bash_instruction_values(config)
    if name == "Read":
        image = (
            "- Can read images visually and PDFs via pages (maximum 20 pages per call), and notebooks as cells with outputs."
            if config.get("claude_read_images_enabled") is True
            else "- Text and notebook reads are available. Direct image reads and visual PDF rendering are disabled; PDF metadata remains available."
        )
        values = {
            "IMAGE_GUIDANCE": image,
            "SIZE_GUIDANCE": f"- Unrestricted full reads above 256KB require allow_large: true; larger reads are bounded by max_file_size ({int(config.get('max_file_size', 5242880))} bytes).",
        }
    elif name == "WebFetch":
        values = {
            "PAGINATION_GUIDANCE": f"- offset is a character position in extracted page text. Each call processes up to {int(config.get('web_fetch_max_content_chars', 100000))} characters and reports the next offset when more remains."
        }
    else:
        values = {}
    prefix = instruction_prefix(name)
    return {
        key: str(config.get(f"{prefix}_{key.lower()}", value))
        for key, value in values.items()
    }


def instruction_config_schema(name: str) -> dict[str, Any]:
    prefix = instruction_prefix(name)
    result = {
        f"{prefix}_description_template": {"type": "string", "required": False},
        f"{prefix}_parameter_descriptions": {
            "type": "object",
            "required": False,
            "additionalProperties": {"type": "string"},
        },
    }
    if name == "Bash":
        result.update(
            {
                "bash_" + key.lower(): {"type": "string", "required": False}
                for key in bash_instruction_values({})
            }
        )
        result["max_output_chars"] = {"type": "integer", "minimum": 1, "default": 10000}
    else:
        result.update(
            {
                f"{prefix}_{key.lower()}": {"type": "string", "required": False}
                for key in tool_instruction_values(name, {})
            }
        )
    return result


def build_tool_schema(
    name: str, config: Mapping[str, Any], *, variables: Mapping[str, str] | None = None
) -> dict[str, Any]:
    source = default_tool_schema(name)
    values = {**tool_instruction_values(name, config), **(variables or {})}
    prefix = instruction_prefix(name)
    template = config.get(f"{prefix}_description_template")
    if not isinstance(template, str):
        template = instruction_asset(f"{prefix}.md")
    description = render_template(template, values).strip()
    configured = config.get(f"{prefix}_parameter_descriptions", {})
    if not isinstance(configured, Mapping):
        raise ValueError(f"{prefix}_parameter_descriptions must be an object")
    params = source["input_schema"]["properties"]
    unknown = configured.keys() - params.keys()
    if unknown:
        raise ValueError(f"Unknown {name} input descriptions: {sorted(unknown)}")
    default_descriptions = {}
    if name == "Bash":
        default_descriptions = {
            "timeout": values["TIMEOUT_GUIDANCE"].removeprefix("- "),
            "run_in_background": values["BACKGROUND_GUIDANCE"].removeprefix("- "),
            "dangerouslyDisableSandbox": "Compatibility field; this runtime does not provide a sandbox, and this flag does not change execution.",
        }
    elif name == "Read":
        default_descriptions = {
            "allow_large": values["SIZE_GUIDANCE"].removeprefix("- ")
        }
    overrides = {**default_descriptions, **configured}
    input_schema = source["input_schema"]
    if overrides:
        input_schema = {
            **input_schema,
            "properties": {
                key: (
                    {
                        **value,
                        "description": render_template(str(overrides[key]), values),
                    }
                    if key in overrides
                    else value
                )
                for key, value in params.items()
            },
        }
    return {**source, "description": description, "input_schema": input_schema}


def limit_bash_output(text: str, limit: int) -> str:
    if limit < 1:
        raise ValueError("max_output_chars must be a positive integer")
    if len(text) <= limit:
        return text
    marker = f"\n[... output truncated; original {len(text)} characters ...]\n"
    if len(marker) >= limit:
        return marker.strip()[:limit]
    keep = limit - len(marker)
    head = (keep + 1) // 2
    return text[:head] + marker + (text[-(keep - head) :] if keep > head else "")
