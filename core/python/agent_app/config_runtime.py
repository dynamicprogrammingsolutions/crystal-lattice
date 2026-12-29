"""Evaluate selected trusted definitions against a separate view of ordinary inputs."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import keyword
import math
from functools import cached_property
from pathlib import Path
import re
from threading import RLock
from types import MappingProxyType, SimpleNamespace
from typing import Any

from agent_core.config_scripts import (
    compile_expression,
    evaluate_expression,
    load_script,
    public_exports,
)
from .config_merge import Policies, is_literal, merge_config


class ConfigEvaluationError(ValueError):
    """A path and bounded explanation suitable for configuration diagnostics."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail if len(detail) <= 512 else detail[:509] + "...")


def validate_script_sources(message: Any, trusted: Any = None) -> None:
    """Legacy system-message scripts must also originate in the selected document.

    Compare at the exact position the feature will interpret. A computed object
    or override must never be able to supply a new script or script filename.
    """

    def check(value: Any, definition: Any, path: str, keys: tuple[str, ...]) -> None:
        if not isinstance(value, dict):
            return
        source = definition if isinstance(definition, dict) else {}
        for key in keys:
            if key in value and value[key] != source.get(key):
                raise ConfigEvaluationError(
                    f"{path}.{key}: requires trusted configuration"
                )

    if not isinstance(message, dict):
        return
    check(message, trusted, "system_message", ("runtime_code",))
    variables = message.get("variables")
    if not isinstance(variables, dict):
        return
    original = trusted.get("variables") if isinstance(trusted, dict) else None
    for name, value in variables.items():
        if not isinstance(value, dict):
            continue
        spec = original.get(name) if isinstance(original, dict) else None
        path = f"system_message.variables.{name}"
        check(value, spec, path, ("runtime_code", "inline_code", "code", "files"))
        condition = spec.get("condition") if isinstance(spec, dict) else None
        check(
            value.get("condition"),
            condition,
            f"{path}.condition",
            ("inline_code", "code"),
        )


class RuntimeValueCache:
    """Application-local memoization. Values follow the immutable config convention."""

    def __init__(self, capacity: int = 256) -> None:
        if capacity < 1:
            raise ValueError("Cache capacity must be positive")
        self._entries: OrderedDict[tuple[str, ...], tuple[str, Any]] = OrderedDict()
        self._capacity = capacity
        self._lock = RLock()

    def resolve(
        self, location: tuple[str, ...], fingerprint: str, compute: Callable[[], Any]
    ) -> Any:
        with self._lock:
            entry = self._entries.get(location)
            if entry is not None and entry[0] == fingerprint:
                self._entries.move_to_end(location)
                return entry[1]
        # Never hold the cache lock while running user Python.
        value = compute()
        with self._lock:
            # Concurrent readers must observe the same value for a shared key.
            entry = self._entries.get(location)
            if entry is not None and entry[0] == fingerprint:
                return entry[1]
            self._entries[location] = (fingerprint, value)
            self._entries.move_to_end(location)
            if len(self._entries) > self._capacity:
                self._entries.popitem(last=False)
        return value


def _json_value(value: Any) -> bool:
    if value is None or isinstance(value, (str, bool, int)):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and _json_value(v) for k, v in value.items())
    return False


def _input_data(value: Any) -> Any:
    """Expose ordinary inputs without making sibling computations order-dependent."""
    if is_literal(value):
        return value["$raw"]
    if isinstance(value, dict):
        return {key: _input_data(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_input_data(item) for item in value]
    return value


_SLOT = re.compile(r"(\\)?\{\{([A-Za-z_][A-Za-z_0-9]*)\}\}")


def render_template(text: str, bindings: Mapping[str, str]) -> str:
    """Replace declared names once. Keep unknown braces and escaped names literal."""

    def replace(match: re.Match[str]) -> str:
        name = match[2]
        if name not in bindings:
            return match[0]
        return match[0][1:] if match[1] else bindings[name]

    return _SLOT.sub(replace, text)


class _Namespace(dict[str, Any]):
    def __init__(self, declarations: Any, inputs: Mapping[str, Any]) -> None:
        super().__init__(CONFIG=MappingProxyType(inputs))
        self.paths = declarations
        self.loaded: dict[Path, SimpleNamespace] = {}

    @staticmethod
    def validate(declarations: Any) -> None:
        if not isinstance(declarations, dict) or is_literal(declarations):
            raise ConfigEvaluationError(
                "$runtime: expected a namespace-to-file mapping"
            )
        for name, path in declarations.items():
            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or keyword.iskeyword(name)
                or name in ("CONFIG", "__builtins__")
                or not isinstance(path, str)
                or not path
            ):
                raise ConfigEvaluationError(
                    f"$runtime.{name}: invalid helper declaration"
                )

    def __missing__(self, name: str) -> Any:
        if name not in self.paths:
            raise KeyError(name)
        try:
            path = Path(self.paths[name]).expanduser().resolve()
            if path not in self.loaded:
                exports = public_exports(
                    load_script(str(path), {"CONFIG": self["CONFIG"]})
                )
                self.loaded[path] = SimpleNamespace(**exports)
            self[name] = self.loaded[path]
            return self[name]
        except Exception as exc:
            raise ConfigEvaluationError(
                f"$runtime.{name}: helper load failed ({type(exc).__name__})"
            ) from None

    @cached_property
    def revisions(self) -> dict[str, tuple[str, int, int]]:
        result = {}
        for name, filename in self.paths.items():
            try:
                stat = Path(filename).expanduser().stat()
                result[name] = (filename, stat.st_mtime_ns, stat.st_size)
            except OSError:
                result[name] = (filename, -1, -1)
        return result


@dataclass(frozen=True)
class _Definition:
    """An atomic, trusted value. Incoming dictionaries cannot create one."""

    value: Any


_NATIVE_SCHEMAS = {
    "tools",
    "request_options.tools",
    "request_options.extra_body.tools",
    "extra_body.tools",
}


def _protect_definitions(value: Any, path: str) -> Any:
    # Merge ordinary objects, never edit an expression or a template in place.
    # Lists (including native schemas) are always replaced as a unit.
    if (
        path in _NATIVE_SCHEMAS
        or isinstance(value, list)
        or (
            isinstance(value, dict)
            and (is_literal(value) or "$code" in value or "$template" in value)
        )
    ):
        return _Definition(value)
    if isinstance(value, dict):
        return {k: _protect_definitions(v, f"{path}.{k}") for k, v in value.items()}
    return value


def evaluate_runtime_values(
    selected: Mapping[str, Any],
    layers: list[tuple[dict[str, Any], Policies]],
    *,
    cache: RuntimeValueCache | None = None,
    scope: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Only walk the trusted tree. Never interpret overrides or computed results."""
    namespace: _Namespace | None = None
    if "$runtime" in selected:
        _Namespace.validate(selected["$runtime"])

    # Tag the trusted tree before folding in untrusted data. A replaced
    # definition disappears before any expression runs, even across a reset.
    merged = {k: _protect_definitions(v, k) for k, v in selected.items() if k != "$runtime"}
    for values, policies in layers:
        merged = merge_config(merged, values, default_mode="shallow", policies=policies)

    def materialize(value: Any, path: str, *, inputs: bool = False) -> Any:
        if isinstance(value, _Definition):
            return _input_data(value.value) if inputs else visit(value.value, path)
        if isinstance(value, dict):
            return {k: materialize(v, f"{path}.{k}", inputs=inputs) for k, v in value.items()}
        return value

    def expression(node: dict[str, Any], path: str) -> Any:
        nonlocal namespace
        if set(node) - {"$code", "memoize_on"} or not isinstance(node["$code"], str):
            raise ConfigEvaluationError(f"{path}: expected a single $code expression")
        keys = node.get("memoize_on", [])
        if not isinstance(keys, list) or not all(
            isinstance(k, str) and k for k in keys
        ):
            raise ConfigEvaluationError(f"{path}.memoize_on: expected setting names")
        if namespace is None:
            inputs = {k: materialize(v, k, inputs=True) for k, v in merged.items()}
            namespace = _Namespace(selected.get("$runtime", {}), inputs)
        env = namespace
        source = node["$code"]

        def compute() -> Any:
            result = evaluate_expression(
                compile_expression(source, "<config:$code>"), env
            )
            if not _json_value(result):
                raise ConfigEvaluationError(
                    f"{path}: expression must return a JSON value"
                )
            return result

        try:
            if cache is None or "memoize_on" not in node or not scope:
                return compute()
            inputs = env["CONFIG"]
            signature = [
                source,
                env.revisions,
                [(k, k in inputs, inputs.get(k)) for k in keys],
            ]
            fingerprint = sha256(
                json.dumps(signature, sort_keys=True).encode()
            ).hexdigest()
            return cache.resolve((*scope, path), fingerprint, compute)
        except ConfigEvaluationError:
            raise
        except Exception as exc:
            raise ConfigEvaluationError(
                f"{path}: expression failed ({type(exc).__name__})"
            ) from None

    def visit(value: Any, path: str) -> Any:
        if path in _NATIVE_SCHEMAS:
            return _input_data(value)
        if isinstance(value, list):
            return [visit(item, f"{path}[{i}]") for i, item in enumerate(value)]
        if not isinstance(value, dict):
            return value
        if is_literal(value):
            return value["$raw"]
        if "$code" in value:
            return expression(value, path)
        if "$template" in value:
            if set(value) != {"$template", "variables"}:
                raise ConfigEvaluationError(f"{path}: expected $template and variables")
            text = visit(value["$template"], f"{path}.$template")
            bindings = visit(value["variables"], f"{path}.variables")
            if not isinstance(text, str):
                raise ConfigEvaluationError(f"{path}.$template: expected text")
            if not isinstance(bindings, dict) or not all(
                isinstance(v, str) for v in bindings.values()
            ):
                raise ConfigEvaluationError(
                    f"{path}.variables: expected a mapping of strings"
                )
            return render_template(text, bindings)
        return {k: visit(v, f"{path}.{k}") for k, v in value.items()}

    values = {k: materialize(v, k) for k, v in merged.items()}
    validate_script_sources(values.get("system_message"), selected.get("system_message"))
    return values
