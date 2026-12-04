from __future__ import annotations

from typing import Any, Mapping


def skill_enabled_config_key(skill_name: str) -> str:
    normalized = skill_name.strip().casefold()
    if not normalized:
        raise ValueError("skill_name must be a non-empty string")
    return f"skill__{normalized}__enabled"


def is_skill_enabled(config: Mapping[str, Any], skill_name: str) -> bool:
    value = config.get(skill_enabled_config_key(skill_name))
    return value if isinstance(value, bool) else True
