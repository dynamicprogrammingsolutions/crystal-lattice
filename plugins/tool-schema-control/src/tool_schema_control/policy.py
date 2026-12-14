"""Resolve policy by semantic identity. No configuration interpreter lives here."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterable

from agent_core.tool_schema import ToolSchema
from agent_core.types import ToolDescriptor


@dataclass(frozen=True)
class Identity:
    plugin: str | None
    name: str


@dataclass(frozen=True)
class Policy:
    label: str
    target: Identity
    fields: dict[str, Any]
    layer: str

    def matches(self, tool: Identity) -> bool:
        return self.target.name == tool.name and self.target.plugin in (
            None,
            tool.plugin,
        )


def policies(config: dict[str, Any]) -> list[Policy]:
    result = []
    for layer in ("tool_schema_defaults", "tool_schema_overrides"):
        entries = config.get(layer)
        if entries is None:
            continue
        if not isinstance(entries, dict):
            raise ValueError(f"{layer} must be a mapping")
        for label, fields in entries.items():
            if not isinstance(label, str) or not label.strip():
                raise ValueError(f"{layer}: tool names must be nonempty strings")
            path = f"{layer}.{label}"
            if not isinstance(fields, dict) or set(fields) - {
                "selector",
                "enabled",
                "description",
                "parameter_descriptions",
            }:
                raise ValueError(f"{path}: invalid policy fields")
            selector = fields.get("selector", {})
            if "selector" in fields and (
                not isinstance(selector, dict)
                or set(selector) != {"plugin_name", "tool_name"}
                or not all(isinstance(s, str) and s for s in selector.values())
            ):
                raise ValueError(f"{path}.selector requires plugin_name and tool_name")
            if "enabled" in fields and not isinstance(fields["enabled"], bool):
                raise ValueError(f"{path}.enabled must be boolean")
            if "description" in fields and not isinstance(fields["description"], str):
                raise ValueError(f"{path}.description must be text")
            params = fields.get("parameter_descriptions", {})
            if not isinstance(params, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in params.items()
            ):
                raise ValueError(f"{path}.parameter_descriptions requires text values")
            result.append(
                Policy(
                    label,
                    Identity(
                        selector.get("plugin_name"), selector.get("tool_name", label)
                    ),
                    fields,
                    layer,
                )
            )
    return result


def identity(tool: ToolDescriptor) -> Identity:
    # Generic config schemas may have no registered interop accessor.
    name = tool.tool_name
    if name == tool.plugin_name:
        name = ToolSchema(tool.schema).name or name
    return Identity(tool.plugin_name, name)


def validate_targets(rules: list[Policy], available: Iterable[Identity]) -> None:
    tools = list(available)
    for rule in rules:
        if sum(rule.matches(tool) for tool in tools) > 1:
            raise ValueError(
                f"{rule.layer}.{rule.label}: ambiguous target, qualify the selector"
            )


def apply(
    schema: dict[str, Any], tool: Identity, rules: list[Policy]
) -> tuple[dict[str, Any], bool, dict[str, str]]:
    sources: dict[str, str] = {}
    enabled = True
    for rule in rules:
        if not rule.matches(tool):
            continue
        fields = rule.fields
        params = fields.get("parameter_descriptions", {})
        schema = ToolSchema(schema).edit(fields.get("description"), params)
        enabled = fields.get("enabled", enabled)
        for field in ("enabled", "description"):
            if field in fields:
                sources[field] = rule.layer
        for key in params:
            sources["parameter_descriptions." + key] = rule.layer
    return schema, enabled, sources


def prepare(
    config: dict[str, Any], tools: list[ToolDescriptor], catalog: list[ToolDescriptor]
) -> list[ToolDescriptor]:
    rules = policies(config)
    validate_targets(rules, map(identity, catalog))
    if config.get("disable_all_tools"):
        return []
    if not rules:
        return tools
    result = []
    for tool in tools:
        schema, enabled, _ = apply(tool.schema, identity(tool), rules)
        if enabled:
            if schema is not tool.schema:
                metadata = {
                    **tool.metadata,
                    "description": ToolSchema(schema).body.get("description", ""),
                }
                tool = replace(tool, schema=schema, metadata=metadata)
            result.append(tool)
    return result


def _choice_name(choice: Any) -> str | None:
    if isinstance(choice, dict):
        body = choice.get("function") or choice
        if isinstance(body, dict):
            return body.get("name")
    return None


def _inspection_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Only expose schema fields. Provider-managed tools can carry private options."""
    if ToolSchema(schema).editable:
        fields = {
            "type",
            "name",
            "description",
            "input_schema",
            "parameters",
            "strict",
            "format",
            "function",
            "cache_control",
        }
    else:
        fields = {"type", "name", "description"}
    visible = {k: v for k, v in schema.items() if k in fields}
    if isinstance(visible.get("function"), dict):
        visible["function"] = {
            k: v
            for k, v in visible["function"].items()
            if k in fields and k != "function"
        }
    return visible


def _row(
    tool: Identity,
    original: dict[str, Any],
    effective: dict[str, Any],
    sources: dict[str, str],
    advertised: bool,
) -> dict[str, Any]:
    view = ToolSchema(effective)
    return {
        "plugin_name": tool.plugin,
        "tool_name": tool.name,
        "format": view.format_id,
        "contributed": _inspection_schema(original),
        "effective": _inspection_schema(effective),
        "advertised": advertised,
        "enabled": advertised,
        "provider_schema": _inspection_schema(effective) if advertised else None,
        "editable": view.editable,
        "sources": sources,
        "inputs": [
            {"path": path, "description": field.get("description"), "editable": True}
            for path, field in view.inputs().items()
        ],
    }


def prepare_payload(
    config: dict[str, Any],
    payload: dict[str, Any],
    catalog: list[ToolDescriptor],
    prepared: list[ToolDescriptor],
    *,
    inspect: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Handle converted, provider-added and explicitly supplied payload definitions."""
    rules = policies(config)
    disabled = bool(config.get("disable_all_tools"))
    contributed = [identity(t) for t in catalog]
    active = {identity(t): t for t in prepared}
    extra = payload.get("extra_body")
    extra = extra if isinstance(extra, dict) else {}
    raw = extra.get("tools", payload.get("tools"))
    rows = []
    names = {t.name for t in contributed}
    provider_only: list[Identity] = []
    outgoing: list[tuple[Identity, dict[str, Any]]] = []
    # Conversion preserves the positions of equal-name tools. Never guess an
    # owner for a separately supplied definition that cannot be disambiguated.
    candidates: dict[str, list[Identity]] = {}
    for item in prepared:
        key = identity(item)
        candidates.setdefault(key.name, []).append(key)
    for schema in raw if isinstance(raw, list) else []:
        if not isinstance(schema, dict):
            raise ValueError("tools must contain schema objects")
        name = ToolSchema(schema).name
        owners = candidates.get(name, [])
        if not owners and name in names:
            if not any(t.name == name for t in active):
                continue
            raise ValueError(f"{name}: ambiguous provider tool definition")
        if owners:
            if len(owners) > 1 and "tools" in extra:
                raise ValueError(f"{name}: ambiguous provider tool override")
            owner = owners.pop(0)
        else:
            owner = Identity(None, name)
            provider_only.append(owner)
        edited, allowed, sources = apply(schema, owner, rules)
        if allowed and not disabled:
            outgoing.append((owner, edited))
        if inspect and owner.plugin is None:
            rows.append(_row(owner, schema, edited, sources, allowed and not disabled))
    validate_targets(rules, [*contributed, *provider_only])
    final = [schema for _, schema in outgoing]
    choice = _choice_name(
        extra.get("tool_choice", payload.get("tool_choice", config.get("tool_choice")))
    )
    if choice and choice not in {owner.name for owner, _ in outgoing}:
        raise ValueError(f"tool_choice refers to an unavailable tool {choice!r}")
    updated = dict(payload)
    if isinstance(raw, list) or disabled or not active:
        # Fold SDK overrides into the single final tools field.
        if "tools" in extra or "tool_choice" in extra:
            updated["extra_body"] = {
                k: v for k, v in extra.items() if k not in ("tools", "tool_choice")
            }
            if "tool_choice" in extra:
                updated["tool_choice"] = extra["tool_choice"]
        if final:
            updated["tools"] = final
        else:
            updated.pop("tools", None)
            updated.pop("tool_choice", None)
    if not inspect:
        return updated, {}
    advertised = {owner: _inspection_schema(item) for owner, item in outgoing}
    for item in catalog:
        key = identity(item)
        selected, enabled, sources = apply(item.schema, key, rules)
        effective = active[key].schema if key in active else selected
        row = _row(key, item.schema, effective, sources, key in advertised)
        row["provider_schema"] = advertised.get(key)
        row["enabled"] = enabled and key in active and not disabled
        rows.append(row)
    unmatched = [
        r.label
        for r in rules
        if not any(r.matches(i) for i in [*contributed, *provider_only])
    ]
    return updated, {
        "tools": rows,
        "provider_tools": [_inspection_schema(t) for t in final],
        "inactive": unmatched,
    }
