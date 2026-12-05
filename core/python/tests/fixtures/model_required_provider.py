"""Provider that needs ``model`` when initialized, like the real providers."""

from typing import Any, Dict, List

from plugins.echo_openai_like_provider import EchoOpenAILikeProvider

#: Provider configs every initialization received, oldest first.
INIT_CONFIGS: List[Dict[str, Any]] = []


class ModelRequiredProvider(EchoOpenAILikeProvider):
    name = "model_required_fixture"

    def init(self, config: Dict[str, Any]) -> Dict[str, Any]:
        model = config.get("model")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("[model_required_fixture] model is required")
        INIT_CONFIGS.append(dict(config))
        return super().init(config)

    def get_config_schema(self) -> Dict[str, Any]:
        return {"model": {"type": "string", "required": True}}
