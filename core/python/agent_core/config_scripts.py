"""Trusted Python primitives shared by configuration and feature adapters."""

from __future__ import annotations

from functools import lru_cache
import os
import runpy
from types import CodeType
from typing import Any, Mapping


def load_script(path: str, inputs: Mapping[str, Any]) -> dict[str, Any]:
    return runpy.run_path(os.path.expanduser(path), init_globals=dict(inputs))


def public_exports(namespace: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in namespace.items() if not key.startswith("_")}


@lru_cache(maxsize=256)
def compile_expression(source: str, filename: str) -> CodeType:
    return compile(source, filename, "eval")


def evaluate_expression(expression: CodeType, namespace: dict[str, Any]) -> Any:
    return eval(expression, namespace)
