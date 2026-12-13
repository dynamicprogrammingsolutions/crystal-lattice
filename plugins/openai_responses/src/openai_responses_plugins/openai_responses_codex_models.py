from __future__ import annotations

import json
from datetime import datetime, timezone
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Any, Dict, Iterable, List, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from agent_core.utils import get_logger

from .verified_ssl import verified_ssl_context


CODEX_GITHUB_API_LATEST_COMMIT_URL = (
    "https://api.github.com/repos/openai/codex/commits/main"
)
CODEX_RAW_MODELS_URL_TEMPLATE = "https://raw.githubusercontent.com/openai/codex/{commit}/codex-rs/models-manager/models.json"
CODEX_RAW_MAIN_MODELS_URL = "https://raw.githubusercontent.com/openai/codex/main/codex-rs/models-manager/models.json"
_USER_AGENT = "openai-responses-codex-models/1.0"
_DEFAULT_MANUAL_MODELS_RELATIVE = "data/openai_chatgpt_manual_models.json"
_DEFAULT_SNAPSHOT_RELATIVE = "data/openai_codex_models.json"
_SNAPSHOT_VERSION = 2
_LIVE_REFRESH_SECONDS = 300
_LIVE_TIMEOUT_SECONDS = 2.0
VERBOSITY_LEVELS = ("low", "medium", "high")
_FALLBACK_REASONING_EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")
# Codex catalog "efforts" that are client-side modes (automatic task
# delegation, persistent execution), not OpenAI Responses wire efforts. They
# are never offered and never forwarded, even when saved in raw request
# options.
CODEX_ONLY_EFFORTS = frozenset({"ultra", "persistent"})
_catalog_lock = Lock()
_catalog_refresh_after = 0.0
_live_catalog: Dict[str, Dict[str, Any]] | None = None
log = get_logger("openai_responses_codex_models")


def default_manual_models_path() -> Path:
    return Path(__file__).resolve().parent / _DEFAULT_MANUAL_MODELS_RELATIVE


def default_snapshot_path() -> Path:
    return Path(__file__).resolve().parent / _DEFAULT_SNAPSHOT_RELATIVE


@lru_cache(maxsize=1)
def load_manual_chatgpt_models(path: str | None = None) -> Dict[str, Any]:
    resource = (
        Path(path)
        if path
        else resources.files(__package__).joinpath(_DEFAULT_MANUAL_MODELS_RELATIVE)
    )
    with resource.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise RuntimeError("invalid manual ChatGPT models payload")
    models = payload.get("models")
    if not isinstance(models, dict):
        raise RuntimeError("manual ChatGPT models payload missing models mapping")
    return payload


@lru_cache(maxsize=1)
def load_codex_models_snapshot(path: str | None = None) -> Dict[str, Any]:
    resource = (
        Path(path)
        if path
        else resources.files(__package__).joinpath(_DEFAULT_SNAPSHOT_RELATIVE)
    )
    with resource.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise RuntimeError("invalid Codex models snapshot payload")
    models = payload.get("models")
    if (
        payload.get("version") not in (1, _SNAPSHOT_VERSION)
        or not isinstance(models, dict)
        or not models
    ):
        raise RuntimeError("incompatible or empty Codex models snapshot")
    for model_id, item in models.items():
        descriptor = normalize_model_descriptor(item)
        if descriptor is None or descriptor["id"] != model_id:
            raise RuntimeError("Codex models snapshot key does not match model ID")
    return payload


def clear_manual_chatgpt_models_cache() -> None:
    load_manual_chatgpt_models.cache_clear()


def clear_codex_models_snapshot_cache() -> None:
    global _catalog_refresh_after, _live_catalog
    with _catalog_lock:
        load_codex_models_snapshot.cache_clear()
        _bundled_catalog.cache_clear()
        _live_catalog = None
        _catalog_refresh_after = 0.0


def _fetch_json(url: str, *, timeout: float) -> Any:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": _USER_AGENT,
        },
    )
    with urlopen(
        request,
        timeout=timeout,
        context=verified_ssl_context(),
    ) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        payload = response.read().decode(charset, errors="replace")
    return json.loads(payload)


def normalize_model_descriptor(item: Any) -> Dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    model_id = item.get("id") or item.get("slug")
    if not isinstance(model_id, str) or not model_id.strip():
        return None

    normalized: Dict[str, Any] = {"id": model_id.strip()}
    model_name = item.get("name") or item.get("display_name")
    if isinstance(model_name, str) and model_name.strip():
        normalized["name"] = model_name.strip()
    description = item.get("description")
    if isinstance(description, str) and description.strip():
        normalized["description"] = description.strip()
    for key in (
        "visibility",
        "default_verbosity",
        "default_reasoning_level",
        "multi_agent_reasoning_effort",
        "multi_agent_version",
    ):
        value = item.get(key)
        if value is not None:
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(f"invalid Codex model {key}")
            normalized[key] = value.strip()
    for key in ("support_verbosity", "supports_reasoning_effort"):
        value = item.get(key)
        if value is not None:
            if not isinstance(value, bool):
                raise RuntimeError(f"invalid Codex model {key}")
            normalized[key] = value
    raw_efforts = item.get("supported_reasoning_levels")
    if raw_efforts is not None:
        if not isinstance(raw_efforts, list):
            raise RuntimeError("invalid Codex supported_reasoning_levels")
        efforts: List[Dict[str, str]] = []
        for level in raw_efforts:
            effort = level.get("effort") if isinstance(level, dict) else None
            if not isinstance(effort, str) or not effort.strip():
                raise RuntimeError("invalid Codex reasoning effort entry")
            entry = {"effort": effort.strip()}
            if isinstance(level.get("description"), str):
                entry["description"] = level["description"]
            efforts.append(entry)
        normalized["supported_reasoning_levels"] = efforts
    return normalized


def normalize_models_payload(payload: Any) -> List[Dict[str, Any]]:
    if not isinstance(payload, dict):
        raise RuntimeError("Codex models payload must be a JSON object")

    raw_models = payload.get("models")
    if not isinstance(raw_models, list):
        raise RuntimeError("Codex models payload missing models list")

    normalized: Dict[str, Dict[str, Any]] = {}
    for item in raw_models:
        descriptor = normalize_model_descriptor(item)
        if descriptor is None or descriptor["id"] in normalized:
            raise RuntimeError("Codex models list has an invalid or duplicate ID")
        normalized[descriptor["id"]] = descriptor
    if not any(
        {"support_verbosity", "supports_reasoning_effort", "supported_reasoning_levels"}
        & entry.keys()
        for entry in normalized.values()
    ):
        raise RuntimeError("empty Codex catalog or missing capability metadata")
    return list(normalized.values())


def _latest_commit_sha(*, timeout: float) -> str | None:
    commit_payload = _fetch_json(CODEX_GITHUB_API_LATEST_COMMIT_URL, timeout=timeout)
    sha = commit_payload.get("sha") if isinstance(commit_payload, dict) else None
    if not isinstance(sha, str) or not sha.strip():
        return None
    return sha.strip()


def fetch_codex_models(*, timeout: float) -> List[Dict[str, Any]]:
    # Discovery does not need the git SHA; use one bounded request.
    return normalize_models_payload(
        _fetch_json(CODEX_RAW_MAIN_MODELS_URL, timeout=timeout)
    )


def fetch_codex_models_with_metadata(
    *, timeout: float
) -> Tuple[List[Dict[str, Any]], str | None]:
    latest_commit = None
    latest_commit_error: Exception | None = None

    try:
        latest_commit = _latest_commit_sha(timeout=timeout)
    except (
        HTTPError,
        URLError,
        TimeoutError,
        json.JSONDecodeError,
        RuntimeError,
    ) as exc:
        latest_commit_error = exc

    fetch_errors: List[str] = []
    urls: List[Tuple[str, str | None]] = []
    if latest_commit:
        urls.append(
            (CODEX_RAW_MODELS_URL_TEMPLATE.format(commit=latest_commit), latest_commit)
        )
    urls.append((CODEX_RAW_MAIN_MODELS_URL, None))

    for url, commit in urls:
        try:
            payload = _fetch_json(url, timeout=timeout)
            return normalize_models_payload(payload), commit
        except (
            HTTPError,
            URLError,
            TimeoutError,
            json.JSONDecodeError,
            RuntimeError,
        ) as exc:
            fetch_errors.append(f"{url}: {exc}")

    details = "; ".join(fetch_errors)
    if latest_commit_error is not None:
        details = (
            f"commit lookup failed: {latest_commit_error}; {details}"
            if details
            else str(latest_commit_error)
        )
    raise RuntimeError(f"failed to fetch Codex models catalog: {details}")


def load_manual_chatgpt_model_descriptors(
    path: str | None = None,
) -> List[Dict[str, Any]]:
    payload = load_manual_chatgpt_models(path)
    models = payload.get("models")
    if not isinstance(models, dict):
        return []

    normalized: List[Dict[str, Any]] = []
    for item in models.values():
        descriptor = normalize_model_descriptor(item)
        if descriptor is not None:
            normalized.append(descriptor)
    return normalized


def load_snapshot_model_descriptors(path: str | None = None) -> List[Dict[str, Any]]:
    payload = load_codex_models_snapshot(path)
    models = payload.get("models")
    if not isinstance(models, dict):
        return []

    normalized: List[Dict[str, Any]] = []
    for item in models.values():
        descriptor = normalize_model_descriptor(item)
        if descriptor is not None:
            normalized.append(descriptor)
    return normalized


def load_manual_chatgpt_model_pricing(
    path: str | None = None,
) -> Dict[str, Dict[str, Any]]:
    payload = load_manual_chatgpt_models(path)
    models = payload.get("models")
    if not isinstance(models, dict):
        return {}

    normalized: Dict[str, Dict[str, Any]] = {}
    for model_id, item in models.items():
        if (
            not isinstance(model_id, str)
            or not model_id.strip()
            or not isinstance(item, dict)
        ):
            continue
        service_tiers = item.get("service_tiers")
        pricing = item.get("pricing")
        if not isinstance(pricing, dict) and not isinstance(service_tiers, dict):
            continue
        entry: Dict[str, Any] = {"model": model_id.strip()}
        if isinstance(pricing, dict):
            entry["pricing"] = pricing
        if isinstance(service_tiers, dict):
            entry["service_tiers"] = service_tiers
        normalized[model_id.strip()] = entry
    return normalized


@lru_cache(maxsize=1)
def _bundled_catalog() -> Dict[str, Dict[str, Any]]:
    try:
        return {item["id"]: item for item in load_snapshot_model_descriptors()}
    except (OSError, ValueError, RuntimeError) as exc:
        log.warning("Bundled Codex catalog is unavailable", error=str(exc))
        return {}


def codex_catalog(*, refresh: bool = False) -> Dict[str, Dict[str, Any]]:
    """Discovery refreshes; hot-path consumers use the same cached catalog."""
    global _catalog_refresh_after, _live_catalog
    if refresh and monotonic() >= _catalog_refresh_after:
        with _catalog_lock:
            if monotonic() >= _catalog_refresh_after:
                try:
                    models = fetch_codex_models(timeout=_LIVE_TIMEOUT_SECONDS)
                    _live_catalog = {item["id"]: item for item in models}
                except (OSError, ValueError, RuntimeError) as exc:
                    log.warning("Using bundled Codex catalog", error=str(exc))
                    _live_catalog = None
                _catalog_refresh_after = monotonic() + _LIVE_REFRESH_SECONDS
    return _live_catalog if _live_catalog is not None else _bundled_catalog()


@dataclass(frozen=True)
class ModelControls:
    efforts: tuple[str, ...]
    verbosity: tuple[str, ...]
    default_effort: str | None
    default_verbosity: str | None


def model_controls(model: Any) -> ModelControls:
    """Resolve an exact model ID; unknown and explicitly disabled are distinct."""
    metadata = codex_catalog().get(model.strip(), {}) if isinstance(model, str) else {}
    return _controls_from_metadata(metadata)


def _controls_from_metadata(metadata: Dict[str, Any]) -> ModelControls:
    raw_efforts = metadata.get("supported_reasoning_levels")
    if metadata.get("supports_reasoning_effort") is False:
        efforts = ()
    elif raw_efforts is None:
        efforts = _FALLBACK_REASONING_EFFORTS
    else:
        # Do not expose Codex-only UI modes as raw wire values.
        efforts = tuple(
            dict.fromkeys(
                level["effort"]
                for level in raw_efforts
                if level["effort"] not in CODEX_ONLY_EFFORTS
            )
        )
    verbosity = () if metadata.get("support_verbosity") is False else VERBOSITY_LEVELS
    default_effort = metadata.get("default_reasoning_level")
    default_verbosity = metadata.get("default_verbosity")
    return ModelControls(
        efforts=efforts,
        verbosity=verbosity,
        default_effort=default_effort if default_effort in efforts else None,
        default_verbosity=default_verbosity if default_verbosity in verbosity else None,
    )


def available_reasoning_efforts() -> list[str]:
    return list(
        dict.fromkeys(
            (
                *_FALLBACK_REASONING_EFFORTS,
                *(
                    effort
                    for metadata in codex_catalog().values()
                    for effort in _controls_from_metadata(metadata).efforts
                ),
            )
        )
    )


def setting_default_description(value: str | None) -> str:
    if value is not None:
        return (
            f"Codex catalog default: {value}. Leave unset to use the provider default."
        )
    return "Leave unset to use the provider default."


def build_snapshot_payload(
    *,
    fetched_at: str,
    model_entries: Iterable[Dict[str, Any]],
    source_commit: str | None = None,
) -> Dict[str, Any]:
    models: Dict[str, Dict[str, Any]] = {}
    for entry in model_entries:
        descriptor = normalize_model_descriptor(entry)
        if descriptor is None:
            continue
        models[descriptor["id"]] = descriptor

    payload: Dict[str, Any] = {
        "version": _SNAPSHOT_VERSION,
        "fetched_at": fetched_at,
        "source_base_url": "https://raw.githubusercontent.com/openai/codex",
        "models": dict(sorted(models.items())),
    }
    if isinstance(source_commit, str) and source_commit.strip():
        payload["source_commit"] = source_commit.strip()
    return payload


def build_live_snapshot_payload(*, timeout: float) -> Dict[str, Any]:
    model_entries, source_commit = fetch_codex_models_with_metadata(timeout=timeout)
    fetched_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return build_snapshot_payload(
        fetched_at=fetched_at,
        model_entries=model_entries,
        source_commit=source_commit,
    )
