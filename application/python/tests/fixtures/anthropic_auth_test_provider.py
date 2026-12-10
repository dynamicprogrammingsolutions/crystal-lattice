from __future__ import annotations

from typing import Any

from agent_core.types import ProviderPlugin


class AnthropicAuthTestProvider(ProviderPlugin):
    """No-network Anthropic-tagged provider for auth UI/action tests."""

    name = "anthropic"
    version = "1.0.0"

    def get_config_schema(self) -> dict[str, Any]:
        return {
            "model": {"type": "string", "required": True},
            "auth_mode": {"type": "string", "default": "oauth"},
        }

    def get_models(self, config: dict[str, Any]) -> list[dict[str, Any]]:
        _ = config
        return [{"id": "fixture-model", "name": "Fixture model"}]

    def get_tags(
        self,
        config: dict[str, Any],
        models: list[dict[str, Any]],
    ) -> list[str]:
        _ = (config, models)
        return ["provider:anthropic"]

    def init(self, config: dict[str, Any]) -> dict[str, Any]:
        return {"config": config, "accumulator": None}


__all__ = ["AnthropicAuthTestProvider"]
