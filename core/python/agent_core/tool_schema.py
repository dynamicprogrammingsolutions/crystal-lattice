"""Immutable description edits for supported tool schema representations."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Iterator, Mapping

from .tool_interop import ToolInteropError


def _pointer_token(name: str) -> str:
    return name.replace("~", "~0").replace("/", "~1")


def _inputs(
    schema: dict[str, Any], prefix: str = ""
) -> Iterator[tuple[str, dict[str, Any]]]:
    for key in ("properties", "patternProperties", "$defs", "definitions"):
        fields = schema.get(key)
        if isinstance(fields, dict):
            for name, child in fields.items():
                if isinstance(child, dict):
                    path = f"{prefix}/{key}/{_pointer_token(name)}"
                    yield path, child
                    yield from _inputs(child, path)
    for key in (
        "items",
        "additionalProperties",
        "contains",
        "oneOf",
        "anyOf",
        "allOf",
        "prefixItems",
    ):
        field = schema.get(key)
        if isinstance(field, dict):
            yield f"{prefix}/{key}", field
            yield from _inputs(field, f"{prefix}/{key}")
        elif isinstance(field, list):
            for index, child in enumerate(field):
                if isinstance(child, dict):
                    path = f"{prefix}/{key}/{index}"
                    yield path, child
                    yield from _inputs(child, path)


def _replace(node: Any, parts: list[str], text: str) -> Any:
    if not parts:
        return {**node, "description": text}
    key = parts[0].replace("~1", "/").replace("~0", "~")
    if isinstance(node, list):
        index = int(key)
        return [
            *node[:index],
            _replace(node[index], parts[1:], text),
            *node[index + 1 :],
        ]
    return {**node, key: _replace(node[key], parts[1:], text)}


@dataclass(frozen=True)
class ToolSchema:
    """Editable surface of a tool definition. Opaque formats are read-only."""

    raw: dict[str, Any]

    @property
    def format_id(self) -> str:
        kind = self.raw.get("type")
        if kind == "function" and isinstance(self.raw.get("function"), dict):
            return "openai.chat_completions.function.tool_schema"
        if kind in ("function", "custom") and self.raw.get("name"):
            return f"openai.responses.{kind}.tool_schema"
        if isinstance(self.raw.get("input_schema"), dict) and self.raw.get("name"):
            return "anthropic.messages.tool_schema"
        return "opaque"

    @property
    def body(self) -> dict[str, Any]:
        return (
            self.raw["function"]
            if self.format_id.startswith("openai.chat_")
            else self.raw
        )

    @property
    def name(self) -> str:
        return str(self.body.get("name") or self.raw.get("type") or "")

    @property
    def editable(self) -> bool:
        return self.format_id != "opaque"

    @property
    def parameter_key(self) -> str:
        return (
            "input_schema" if self.format_id.startswith("anthropic.") else "parameters"
        )

    def inputs(self) -> dict[str, dict[str, Any]]:
        params = self.body.get(self.parameter_key)
        if (
            not self.editable
            or self.raw.get("type") == "custom"
            or not isinstance(params, dict)
        ):
            return {}
        return dict(_inputs(params))

    def edit(
        self, description: str | None, parameters: Mapping[str, str]
    ) -> dict[str, Any]:
        if description is None and not parameters:
            return self.raw
        if not self.editable:
            raise ToolInteropError(
                f"{self.name}: schema does not support description edits"
            )
        body = self.body
        if description is not None:
            body = {**body, "description": description}
        if parameters:
            inputs = self.inputs()
            params = body.get(self.parameter_key)
            for name, text in parameters.items():
                path = (
                    name
                    if name.startswith("/")
                    else "/properties/" + _pointer_token(name)
                )
                if path not in inputs or re.search(r"~(?![01])", path):
                    raise ToolInteropError(f"{self.name}: unknown input path {name!r}")
                params = _replace(params, path[1:].split("/"), text)
            body = {**body, self.parameter_key: params}
        return body if self.raw is self.body else {**self.raw, "function": body}
