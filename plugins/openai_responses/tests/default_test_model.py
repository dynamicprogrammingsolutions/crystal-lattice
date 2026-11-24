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
