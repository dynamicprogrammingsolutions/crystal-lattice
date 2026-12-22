"""Present only the public, provider-facing part of a tool inspection."""

from typing import Any

import yaml

from agent_core.tool_schema import ToolSchema


class _DisplayDumper(yaml.SafeDumper):
    # Repeated input schemas should be readable without following YAML aliases.
    def ignore_aliases(self, data: Any) -> bool:
        return True


def _represent_text(dumper: _DisplayDumper, text: str) -> yaml.ScalarNode:
    return dumper.represent_scalar(
        "tag:yaml.org,2002:str", text, style="|" if "\n" in text else None
    )


_DisplayDumper.add_representer(str, _represent_text)


def format_inspection(data: dict[str, Any]) -> str:
    """Keep provider fields intact, with metadata outside the schema."""
    tools = []
    unavailable = []
    for row in data["tools"]:
        identity = {"name": row["tool_name"]}
        if row["plugin_name"]:
            identity["plugin"] = row["plugin_name"]
        if not row["advertised"]:
            unavailable.append(identity)
            continue
        schema = row["provider_schema"]
        tools.append(
            {**identity, "format": ToolSchema(schema).format_id, "schema": schema}
        )

    report: dict[str, Any] = {"tools": tools}
    if unavailable:
        report["unavailable_tools"] = unavailable
    if data["inactive"]:
        report["inactive_settings"] = data["inactive"]
    return yaml.dump(
        report, Dumper=_DisplayDumper, sort_keys=False, allow_unicode=True, width=96
    )
