#!/usr/bin/env python
"""Benchmark OpenAI prompt caching across request variants and model lines.

Measures the backend-reported ``cached_tokens`` for the same conversation
shape under different cache configurations, using the real application
request path (``AgentApplication``) with ChatGPT credentials. Nothing here
is an assertion: the script reports numbers; the decision is recorded in
``docs/development/cost-estimation.md``.

Usage::

    python plugins/openai_responses/scripts/benchmark_prompt_cache.py probe \
        [--model gpt-5.6-luna] [--state-dir DIR]
    python plugins/openai_responses/scripts/benchmark_prompt_cache.py run \
        --models gpt-5.6-luna,gpt-6.1-terra,gpt-6.2-sol \
        --variants implicit,implicit-12h,implicit-breakpoints,explicit-breakpoints \
        --rounds 12 --gap 15 [--idle-minutes 35] --out tmp/prompt_cache_benchmark
    python plugins/openai_responses/scripts/benchmark_prompt_cache.py report \
        --out tmp/prompt_cache_benchmark

Credentials come from ``CHATGPT_TEST_STATE_DIR`` (default
``plugins/chatgpt-auth-app/tests/.manual-state``), the same saved login the
``saved_credentials`` tests use. The full matrix costs roughly 4-5M input
tokens on the ChatGPT subscription; run one model line at a time when in
doubt.

Variants (all share the same prompt; each gets its own session and
``prompt_cache_key``):

- ``implicit``: today's defaults.
- ``implicit-12h``: ``prompt_cache_ttl: 12h``.
- ``implicit-breakpoints``: ``prompt_cache_breakpoints: auto`` (developer
  block + last user message), implicit mode kept so the latest tool response
  is still written.
- ``explicit-breakpoints``: ``prompt_cache_mode: explicit`` +
  ``prompt_cache_breakpoints: auto``.

Requests of all variants are interleaved round-robin so backend drift affects
every variant alike. After the rounds, the script sleeps ``--idle-minutes``
and sends one more request per variant to compare 30-minute and 12-hour
coverage.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[3]
for _path in (
    REPO_ROOT / "application/python",
    REPO_ROOT / "core/python",
    REPO_ROOT / "plugins/openai_responses/src",
    REPO_ROOT / "plugins/feature-system-message/src",
):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from agent_app.application_future import AgentApplication  # noqa: E402
from agent_app.events import InMemoryEventStore  # noqa: E402

DEFAULT_STATE_DIR = (
    REPO_ROOT / "plugins" / "chatgpt-auth-app" / "tests" / ".manual-state"
)

VARIANTS: Dict[str, Dict[str, Any]] = {
    "implicit": {},
    "implicit-12h": {"prompt_cache_ttl": "12h"},
    "implicit-breakpoints": {"prompt_cache_breakpoints": "auto"},
    "explicit-breakpoints": {
        "prompt_cache_mode": "explicit",
        "prompt_cache_breakpoints": "auto",
    },
}

# A stable developer prompt of roughly 12k tokens, like a real project prompt.
DEVELOPER_PROMPT = (
    "You are a precise assistant working inside a tool loop. "
    "Reply with exactly the requested text and nothing else.\n\n# Reference notes\n\n"
    + "\n".join(
        f"{i}. The quick brown fox jumps over the lazy dog near the river bank "
        f"while the orchestrator records the result of step {i} for the audit trail."
        for i in range(1, 361)
    )
)


def _tool(
    name: str, description: str, properties: Dict[str, Any], required: List[str]
) -> Dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


# Four tools whose descriptions add up to roughly 3.7k tokens, like the
# production tools block (core tool schema format; the provider converts it).
TOOLS = [
    _tool(
        "lookup",
        "Look up a record. " + "Use this tool to fetch details. " * 60,
        {
            "key": {"type": "string", "description": "Record key. " + "Key. " * 40},
            "verbose": {"type": "boolean", "description": "Verbose. " + "Flag. " * 40},
        },
        ["key"],
    ),
    _tool(
        "store",
        "Store a record. " + "Use this tool to save details. " * 60,
        {
            "key": {"type": "string", "description": "Record key. " + "Key. " * 40},
            "value": {
                "type": "string",
                "description": "Record value. " + "Value. " * 40,
            },
        },
        ["key", "value"],
    ),
    _tool(
        "list_records",
        "List records. " + "Use this tool to enumerate records. " * 60,
        {},
        [],
    ),
    _tool(
        "summarize",
        "Summarize records. " + "Use this tool to summarize. " * 60,
        {"filter": {"type": "string", "description": "Filter. " + "Filter. " * 40}},
        [],
    ),
]

# Synthetic tool output of roughly 1.5k tokens per round.
TOOL_OUTPUT = "\n".join(
    f"row {i}: status=ok latency_ms={i} payload=abcdefghijklmnopqrstuvwxyz0123456789"
    for i in range(1, 121)
)


def _credentials_path(state_dir: Path) -> Path:
    return state_dir / "auth" / "chatgpt-auth.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class BenchmarkTools:
    """Static tool catalog; the benchmark never executes tools (no model calls)."""

    name = "benchmark_tools"
    version = "0.0.1"

    def get_tool_schemas(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        return TOOLS

    def execute_tool(
        self, tool_name: str, arguments: Dict[str, Any], state: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {"ok": True}

    def format_tool_result(self, result: Dict[str, Any], state: Dict[str, Any]) -> str:
        return json.dumps(result)


def _credentials_path(state_dir: Path) -> Path:
    return state_dir / "auth" / "chatgpt-auth.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class _ToolPlugin:
    """Static tool catalog; the benchmark never executes tools (no model calls)."""

    name = "benchmark_tools"
    version = "0.0.1"

    def get_tool_schemas(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        return TOOLS

    def init(self, config: Dict[str, Any]) -> Dict[str, Any]:
        return {}

    def execute_tool(
        self, tool_name: str, arguments: Dict[str, Any], state: Dict[str, Any]
    ) -> Any:
        return {"ok": True}

    def format_tool_result(self, result: Any, state: Dict[str, Any]) -> Any:
        return result


def _build_app(
    workdir: Path,
    model: str,
    variant_config: Dict[str, Any],
    journal: Path,
    *,
    config_dir: Path,
    instance: str,
) -> AgentApplication:
    """Build one application instance.

    ``config_dir`` must be shared by every instance of the process: the
    application installs a process-wide ``CONFIG_DIR`` overlay and refuses a
    second, different value. Sessions, journals and caches stay per instance.
    """
    workdir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "plugin_cache_dir": str(config_dir / ".plugin_cache"),
        "providers": {
            "openai": {
                "provider": "openai_responses",
                "model": model,
                "auth_mode": "chatgpt",
                "chatgpt_credentials_path": str(_credentials_path(_state_dir())),
                "chatgpt_base_url": os.getenv("OPENAI_CHATGPT_BASE_URL")
                or "https://chatgpt.com/backend-api/codex",
                "chatgpt_usage_journal_path": str(journal),
                "timeout": 180,
                "system_message": DEVELOPER_PROMPT,
                "enable_terminal_error_retries": True,
                **variant_config,
            }
        },
        "plugins": [
            "openai_responses_plugins.openai_responses_provider.OpenAIResponsesProvider",
            "openai_responses_plugins.openai_responses_prompt_caching_extension.OpenAIResponsesPromptCachingExtension",
            "openai_responses_plugins.openai_responses_usage_extension.OpenAIResponsesUsageExtension",
            "openai_responses_plugins.openai_responses_tools_extension.OpenAIResponsesToolsExtension",
            "feature_system_message.system_message_feature.SystemMessageFeature",
            "openai_responses_plugins.openai_responses_chatgpt_auth_feature.OpenAIResponsesChatGPTAuthFeature",
            f"{__name__}.BenchmarkTools",
        ],
        "agents": {"default": {"provider": "openai"}},
    }
    config_dir.mkdir(parents=True, exist_ok=True)
    path = config_dir / f"config_{instance}.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return AgentApplication(
        str(path), str(workdir / "sessions"), event_store=InMemoryEventStore()
    )


def _state_dir() -> Path:
    raw = os.getenv("CHATGPT_TEST_STATE_DIR")
    return Path(raw).expanduser() if raw and raw.strip() else DEFAULT_STATE_DIR


def _turn_native_items(index: int) -> List[Dict[str, Any]]:
    call_id = f"call_bench_{index}"
    return [
        {
            "type": "function_call",
            "call_id": call_id,
            "name": "lookup",
            "arguments": json.dumps({"key": f"record-{index}", "verbose": True}),
        },
        {"type": "function_call_output", "call_id": call_id, "output": TOOL_OUTPUT},
    ]


def _append_history(
    app: AgentApplication,
    core: Any,
    base_config: Dict[str, Any],
    session: Any,
    items: List[Dict[str, Any]],
) -> Any:
    native = list((session.metadata or {}).get("native_messages") or [])
    native.extend(items)
    messages, rebuilt_native = core._rebuild_core_from_native(
        native,
        base_config,
        context=app._context.build_core_handoff_context(base_config=base_config),
    )
    updated = type(session)(
        session_id=session.session_id,
        messages=messages,
        metadata={
            **(session.metadata or {}),
            "native_messages": rebuilt_native,
            "native_messages_integrity": core._compute_native_integrity(messages),
        },
    )
    app.save_session(updated)
    return updated


def _read_journal(journal: Path) -> List[Dict[str, Any]]:
    if not journal.exists():
        return []
    return [
        json.loads(line) for line in journal.read_text().splitlines() if line.strip()
    ]


def _last_usage(journal: Path, session_id: str) -> Optional[Dict[str, Any]]:
    for record in reversed(_read_journal(journal)):
        if (
            record.get("type") == "request_usage"
            and record.get("session_id") == session_id
        ):
            usage = record.get("usage") or {}
            details = usage.get("input_tokens_details") or {}
            return {
                "ts": record.get("timestamp"),
                "model": record.get("model"),
                "input_tokens": usage.get("input_tokens"),
                "cached_tokens": details.get("cached_tokens"),
                "cache_write_tokens": details.get("cache_write_tokens"),
                "cache_write_tokens_details": details.get("cache_write_tokens_details"),
                "output_tokens": usage.get("output_tokens"),
            }
    return None


def _send(
    app: AgentApplication, session_id: str, prompt: Optional[str] = None
) -> Dict[str, Any]:
    """Send one request; ``prompt`` adds a user turn first (None: the history ends with a tool output)."""
    loaded = app.load_session(session_id)
    assert loaded is not None
    core, base_config, session = loaded
    if prompt is not None:
        session = core.add_message(session, "user", prompt, config=base_config)
        app.save_session(session)
    started = time.time()
    events = list(app.send_request(core, session, base_config, stream=True))
    elapsed = time.time() - started
    errors = [ev for ev in events if ev.get("type") == "error"]
    final = next(
        (ev for ev in reversed(events) if ev.get("type") == "request_completed"), None
    )
    return {
        "elapsed_s": round(elapsed, 2),
        "ok": final is not None and not errors,
        "errors": [str(e)[:900] for e in errors],
    }


def _ratio(usage: Optional[Dict[str, Any]]) -> Optional[float]:
    if not usage or not usage.get("input_tokens"):
        return None
    return round((usage.get("cached_tokens") or 0) / usage["input_tokens"], 4)


# --------------------------------------------------------------------------- probe


def run_probe(model: str, out: Path) -> int:
    """Check what the endpoint accepts; prints one line per probe."""
    results: List[Dict[str, Any]] = []
    probes = [
        ("breakpoint-on-text", {"prompt_cache_breakpoints": "auto"}),
        ("ttl-12h", {"prompt_cache_ttl": "12h"}),
        ("ttl-30m", {"prompt_cache_ttl": "30m"}),
        (
            "explicit-breakpoint-on-text",
            {"prompt_cache_mode": "explicit", "prompt_cache_breakpoints": "auto"},
        ),
        (
            "breakpoint-on-tool-output",
            {
                "prompt_cache_breakpoints": "auto",
                "prompt_cache_tool_output_breakpoint": True,
            },
        ),
    ]
    for name, variant in probes:
        workdir = out / "probe" / name
        app = _build_app(
            workdir,
            model,
            variant,
            workdir / "journal.ndjson",
            config_dir=out / "config",
            instance=f"probe_{name}",
        )
        core, _base, session = app.create_session("default")
        if name.startswith("breakpoint-on-tool-output"):
            session = _append_history(app, core, _base, session, _turn_native_items(0))
        result = _send(
            app, session.session_id, f"Reply with exactly: PROBE_{name.upper()}"
        )
        usage = _last_usage(workdir / "journal.ndjson", session.session_id)
        results.append(
            {
                "probe": name,
                "model": model,
                "ok": result["ok"],
                "errors": result["errors"],
                "usage": usage,
            }
        )
        print(
            f"{name:32} {'accepted' if result['ok'] else 'REJECTED'} {result['errors'][:1]} usage={usage}"
        )
    (out / "probe").mkdir(parents=True, exist_ok=True)
    (out / "probe" / "results.json").write_text(json.dumps(results, indent=2))
    return 0 if all(r["ok"] for r in results) else 1


# --------------------------------------------------------------------------- run


def run_matrix(args: argparse.Namespace, out: Path) -> int:
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        print(f"unknown variants: {unknown}; choose from {sorted(VARIANTS)}")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    ndjson = out / "results.ndjson"
    apps: Dict[str, AgentApplication] = {}
    sessions: Dict[str, str] = {}
    journals: Dict[str, Path] = {}
    for model in models:
        for variant in variants:
            key = f"{model}/{variant}"
            workdir = out / "runs" / model / variant
            journals[key] = workdir / "journal.ndjson"
            app = _build_app(
                workdir,
                model,
                VARIANTS[variant],
                journals[key],
                config_dir=out / "config",
                instance=f"{model}_{variant}".replace(".", "_").replace("/", "_"),
            )
            core, _base, session = app.create_session("default")
            apps[key] = app
            sessions[key] = session.session_id

    def _record(key: str, phase: str, round_index: int, result: Dict[str, Any]) -> None:
        model, variant = key.split("/", 1)
        usage = _last_usage(journals[key], sessions[key])
        row = {
            "ts": _now(),
            "phase": phase,
            "round": round_index,
            "model": model,
            "variant": variant,
            "ok": result["ok"],
            "elapsed_s": result["elapsed_s"],
            "errors": result["errors"],
            "usage": usage,
            "ratio": _ratio(usage),
        }
        with open(ndjson, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        print(
            f"{phase:6} r{round_index:02} {key:40} ok={row['ok']} in={usage and usage.get('input_tokens')} cached={usage and usage.get('cached_tokens')} ratio={row['ratio']}"
        )

    keys = list(apps)
    # Warm-up (first request per session writes the cache) then interleaved rounds.
    for key in keys:
        _record(
            key,
            "warmup",
            0,
            _send(apps[key], sessions[key], "Reply with exactly: WARMUP"),
        )
    for round_index in range(1, args.rounds + 1):
        for key in keys:
            loaded = apps[key].load_session(sessions[key])
            assert loaded is not None
            core, base_config, session = loaded
            _append_history(
                apps[key], core, base_config, session, _turn_native_items(round_index)
            )
            # Like a real tool-loop step, the request ends with the tool output.
            _record(key, "round", round_index, _send(apps[key], sessions[key]))
            time.sleep(args.gap)
    if args.idle_minutes > 0:
        print(f"idling {args.idle_minutes} minutes before the after-idle round ...")
        time.sleep(args.idle_minutes * 60)
        for key in keys:
            _record(
                key,
                "after-idle",
                args.rounds + 1,
                _send(apps[key], sessions[key], "Reply with exactly: AFTER_IDLE"),
            )
    print(f"\nresults: {ndjson}")
    return 0


# --------------------------------------------------------------------------- report


def run_report(out: Path) -> int:
    ndjson = out / "results.ndjson"
    rows = [
        json.loads(line) for line in ndjson.read_text().splitlines() if line.strip()
    ]
    by: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for row in rows:
        key = f"{row['model']}/{row['variant']}"
        by.setdefault(key, {"round": [], "after-idle": [], "warmup": []})[
            row["phase"]
        ].append(row)
    lines = [
        "# Prompt cache benchmark",
        "",
        f"Generated {_now()} from `{ndjson}`.",
        "",
        "Hit = cached/input >= 0.75, partial >= 0.10, miss below. Rounds exclude the warm-up.",
        "",
        "| model/variant | rounds | hit | partial | miss | mean ratio | after-idle cached/input | cache writes | rejected |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for key, phases in by.items():
        rounds = phases["round"]
        hits = sum(1 for r in rounds if (r["ratio"] or 0) >= 0.75)
        partials = sum(1 for r in rounds if 0.10 <= (r["ratio"] or 0) < 0.75)
        misses = sum(1 for r in rounds if (r["ratio"] or 0) < 0.10)
        ratios = [r["ratio"] for r in rounds if r["ratio"] is not None]
        mean = round(sum(ratios) / len(ratios), 3) if ratios else None
        idle = phases["after-idle"][-1]["usage"] if phases["after-idle"] else None
        idle_text = (
            f"{idle.get('cached_tokens')}/{idle.get('input_tokens')}" if idle else "-"
        )
        writes = sum((r["usage"] or {}).get("cache_write_tokens") or 0 for r in rounds)
        rejected = sum(1 for r in rounds if not r["ok"])
        lines.append(
            f"| {key} | {len(rounds)} | {hits} | {partials} | {misses} | {mean} | {idle_text} | {writes} | {rejected} |"
        )
    lines += ["", "## Per request", ""]
    for row in rows:
        u = row["usage"] or {}
        lines.append(
            f"- {row['phase']} r{row['round']} {row['model']}/{row['variant']}: ok={row['ok']} "
            f"in={u.get('input_tokens')} cached={u.get('cached_tokens')} ratio={row['ratio']} "
            f"writes={u.get('cache_write_tokens')} {('ERROR ' + str(row['errors'])) if row['errors'] else ''}"
        )
    report = out / "report.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[: 12 + len(by)]))
    print(f"\nreport: {report}")
    return 0


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser(
        "probe", help="check which explicit cache fields the endpoint accepts"
    )
    probe.add_argument("--model", default="gpt-5.6-luna")
    probe.add_argument(
        "--out", default=str(REPO_ROOT / "tmp" / "prompt_cache_benchmark")
    )
    run = sub.add_parser("run", help="run the interleaved variant matrix")
    run.add_argument("--models", default="gpt-5.6-luna,gpt-6.1-terra,gpt-6.2-sol")
    run.add_argument(
        "--variants",
        default="implicit,implicit-12h,implicit-breakpoints,explicit-breakpoints",
    )
    run.add_argument("--rounds", type=int, default=12)
    run.add_argument("--gap", type=float, default=15.0, help="seconds between requests")
    run.add_argument(
        "--idle-minutes",
        type=float,
        default=0.0,
        help="idle period before the final round",
    )
    run.add_argument("--out", default=str(REPO_ROOT / "tmp" / "prompt_cache_benchmark"))
    report = sub.add_parser("report", help="summarize results.ndjson into report.md")
    report.add_argument(
        "--out", default=str(REPO_ROOT / "tmp" / "prompt_cache_benchmark")
    )
    args = parser.parse_args(argv)
    out = Path(args.out).expanduser()
    if not _credentials_path(_state_dir()).exists():
        print(
            f"saved ChatGPT login not found at {_credentials_path(_state_dir())}; set CHATGPT_TEST_STATE_DIR"
        )
        return 3
    if args.command == "probe":
        return run_probe(args.model, out)
    if args.command == "run":
        return run_matrix(args, out)
    return run_report(out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
