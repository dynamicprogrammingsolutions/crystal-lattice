"""Application-level plugin manager.

The plugin manager is intentionally thin: it only orchestrates across plugin
sources. Each source owns the low-level work to resolve a spec into one or more
plugin classes (installation/cloning, descriptor parsing, importing, etc.).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from agent_app.plugin_cache import PluginCache
from agent_core.utils import get_logger
from agent_app.plugin_sources.types import (
    PluginContext,
    PluginResolution,
    PluginSource,
)


# Receives progress events of plugin preparation and installation: the
# event's name and its fields.
ProgressCallback = Callable[[str, Mapping[str, Any]], None]

# The level each event is logged at in the application log. The output of an
# installation's child process is detail: it is in the log at debug level and
# never on the console. Every event but a failure is for the log only
# (``log_only``): the console shows it only at debug level.
_EVENT_LEVELS = {
    "plugin_resolve_started": "info",
    "plugin_resolve_finished": "info",
    "plugin_resolve_failed": "error",
    "plugin_install_started": "info",
    "plugin_install_finished": "info",
    "plugin_install_failed": "error",
    "plugin_install_output": "debug",
}

# How long a plugin's name is in an event.
PLUGIN_NAME_LIMIT = 120


def display_spec(spec: Any) -> str:
    """What a plugin is called in progress events: its path, url, or name."""
    name = str(spec)
    if isinstance(spec, Mapping):
        for key in ("path", "url", "file", "name", "id"):
            value = spec.get(key)
            if isinstance(value, str) and value.strip():
                name = value
                break
    name = name.strip()
    return name if len(name) <= PLUGIN_NAME_LIMIT else name[: PLUGIN_NAME_LIMIT - 1] + "…"


class PluginManager:
    def __init__(
        self,
        *,
        cache_dir: Path,
        policy: Optional[Mapping[str, Any]] = None,
        sources: Optional[List[PluginSource]] = None,
        progress: Optional[ProgressCallback] = None,
    ) -> None:
        self.cache_dir = cache_dir
        self._progress = progress
        self._cache = PluginCache(cache_dir)
        policy_dict: Dict[str, Any] = dict(policy or {})
        pip_args = policy_dict.get("pip_args") or []
        explicit_pip_cache = any(
            isinstance(arg, str) and (arg == "--cache-dir" or arg.startswith("--cache-dir="))
            for arg in pip_args
        )
        self._default_pip_cache = "pip_cache_dir" not in policy_dict and not explicit_pip_cache
        if self._default_pip_cache:
            policy_dict["pip_cache_dir"] = None
        policy_dict["_cache_in_use"] = self._cache.in_use_by_other
        self.policy: Mapping[str, Any] = policy_dict
        if sources is None:
            self.sources = self._default_sources()
        else:
            self.sources = list(sources)

    def _default_sources(self) -> List[PluginSource]:
        from agent_app.plugin_sources import (
            BashToolSource,
            DottedClassSource,
            GitRepoSource,
            LocalPathRepoSource,
            NodeToolSource,
        )
        from agent_app.plugin_sources.install import PipTargetInstallStrategy

        installer = PipTargetInstallStrategy()
        return [
            DottedClassSource(),
            NodeToolSource(),
            BashToolSource(),
            LocalPathRepoSource(installer=installer),
            GitRepoSource(installer=installer),
        ]

    def _default_pip_cache_dir(self, cache_dir: Path) -> Path:
        if cache_dir.name == "plugins":
            return cache_dir.parent / "pip"
        return cache_dir / "pip"

    def resolve_all(
        self,
        specs: Any,
        *,
        position: Optional[Tuple[int, int]] = None,
    ) -> PluginResolution:
        """Resolve plugin specs into classes.

        Args:
            specs: A list of specs, or a single spec. Specs are strings or dicts.
            position: The index and the total of this spec among all the
                plugins of the application, when the caller knows them. They
                are reported with every event.

        Returns:
            PluginResolution with accumulated classes and errors.

        Every plugin is reported when its resolution starts and when it ends;
        the sources report what they install. The events go to the application
        log, and to ``progress`` when one was given.
        """
        items: List[Any]
        if specs is None:
            items = []
        elif isinstance(specs, list):
            items = specs
        else:
            items = [specs]

        logger = get_logger("PluginManager")
        # Where the plugin being resolved stands among all of them; the
        # sources report an installation without knowing that.
        place: Dict[str, Any] = {}

        def report(event: str, fields: Mapping[str, Any]) -> None:
            merged = dict(fields)
            for key in ("index", "total"):
                if merged.get(key) is None and place.get(key) is not None:
                    merged[key] = place[key]
            level = _EVENT_LEVELS.get(event, "debug")
            # Started and finished are for the log: the console shows one
            # line per plugin through the application, and a program that
            # resolves plugins keeps its standard output for its own output.
            # A failure is what a person needs to see, on the console too.
            getattr(logger, level)(event, **merged, log_only=level != "error")
            if self._progress is not None:
                self._progress(event, merged)

        ctx = PluginContext(
            cache_dir=self.cache_dir,
            policy=self.policy,
            claim=self._cache.claim,
            progress=report,
        )
        classes: List[type] = []
        errors: List[Dict[str, Any]] = []
        total = len(items) if position is None else position[1]
        first_index = 1 if position is None else position[0]

        with self._cache.locked():
            for offset, spec in enumerate(items):
                index = first_index + offset
                fields = {"plugin": display_spec(spec), "index": index, "total": total}
                place = fields
                started = time.monotonic()
                report("plugin_resolve_started", fields)
                src = self._find_source(spec)
                if src is None:
                    error = {
                        "type": "plugin_path_invalid",
                        "detail": "No plugin source supports the given spec",
                        "path": spec,
                    }
                    errors.append(error)
                    report("plugin_resolve_failed", {**fields, "errors": [error]})
                    continue
                res = src.resolve(spec, ctx)
                classes.extend(res.classes)
                errors.extend(res.errors)
                done = {**fields, "duration_s": round(time.monotonic() - started, 3)}
                if res.errors:
                    report("plugin_resolve_failed", {**done, "errors": res.errors})
                else:
                    report("plugin_resolve_finished", done)

        return PluginResolution(classes=classes, errors=errors)

    def cleanup(self) -> None:
        with self._cache.locked():
            pip_cache = (
                self._default_pip_cache_dir(self.cache_dir) if self._default_pip_cache else None
            )
            self._cache.cleanup(pip_cache=pip_cache)

    def close(self) -> None:
        self._cache.close()

    def _find_source(self, spec: Any) -> Optional[PluginSource]:
        for src in self.sources:
            try:
                if src.supports(spec):
                    return src
            except Exception:
                continue
        return None


__all__ = ["PluginManager"]
