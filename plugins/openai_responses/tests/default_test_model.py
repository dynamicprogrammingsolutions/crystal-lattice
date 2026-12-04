"""Shared default ChatGPT test model for saved-login tests.

ChatGPT manual-integration tests default to the newest flagship
(``gpt-X.Y-sol``) model published in the checked-in Codex models snapshot, so
a model release does not require editing per-file fallback ids. Set
``OPENAI_RESPONSES_CHATGPT_MODEL`` to override the default for a single run.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

_SNAPSHOT_PATH = (
    Path(__file__)
    .resolve()
    .parents[1]
    .joinpath("src", "openai_responses_plugins", "data", "openai_codex_models.json")
)
_SOL_ID_PATTERN = re.compile(r"^gpt-(\d+)\.(\d+)-sol$")


def default_chatgpt_test_model() -> str:
    """Return the ChatGPT test model for this run.

    Prefers the ``OPENAI_RESPONSES_CHATGPT_MODEL`` environment variable; falls
    back to the highest-versioned ``gpt-X.Y-sol`` entry in the checked-in
    Codex models snapshot (the flagship family OpenAI publishes first).
    """

    override = os.getenv("OPENAI_RESPONSES_CHATGPT_MODEL")
    if override:
        return override

    payload = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    candidates = []
    for model_id in payload.get("models", {}):
        match = _SOL_ID_PATTERN.match(model_id)
        if match:
            candidates.append(((int(match.group(1)), int(match.group(2))), model_id))
    if not candidates:
        raise AssertionError(
            "no gpt-X.Y-sol flagship found in checked-in Codex models snapshot"
        )
    return max(candidates)[1]


_PRICING_PATH = _SNAPSHOT_PATH.with_name("openai_model_pricing.json")
_LINE_ID_PATTERN = re.compile(r"^gpt-(\d+\.\d+)-[a-z]+$")


def cheapest_chatgpt_test_model(line: str) -> str:
    """Return the cheapest ChatGPT model of one ``gpt-X.Y`` line.

    ``line`` is the ``gpt-X.Y`` prefix. The cheapest model is the one with the
    lowest input price per million tokens in the checked-in pricing snapshot,
    among the line's models present in the Codex models snapshot; ties resolve
    on the output price. Raises when the line has no models, so a renamed or
    removed line surfaces in the test run instead of silently testing another.
    """
    payload = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    pricing = json.loads(_PRICING_PATH.read_text(encoding="utf-8")).get("models", {})
    prefix = f"{line}-"
    candidates = []
    for model_id in payload.get("models", {}):
        if not model_id.startswith(prefix) or not _LINE_ID_PATTERN.match(model_id):
            continue
        price = pricing.get(model_id) or {}
        price = price.get("pricing") or price
        input_price = price.get("input_per_1m")
        output_price = price.get("output_per_1m")
        if isinstance(input_price, (int, float)) and isinstance(
            output_price, (int, float)
        ):
            candidates.append(((input_price, output_price), model_id))
    if not candidates:
        raise AssertionError(f"no priced model found for line {line!r}")
    return min(candidates)[1]
