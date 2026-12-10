"""Run the FastAPI backend for TypeScript integration tests.

This script is intended to be spawned by Vitest/Jest integration tests.
It boots the real `agent_terminal_app.server` FastAPI app, but injects a
custom `AgentApplication` instance using a provided config + session root.

The goal is a deterministic, hermetic backend for end-to-end tests that
exercise:

- Python plugins (providers, features)
- Session persistence and event store semantics
- The TypeScript SDK (`RestAgentBackend`, `ChatController`)

Usage:

  python packages/frontend-sdk/src/integration/run_backend_server_for_ts_integration_tests.py \
    --config /path/to/config.json \
    --sessions /tmp/sessions \
    --port 9010
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
from pathlib import Path
import time


def _add_repo_paths() -> None:
    repo_root = Path(__file__).resolve().parents[4]
    core_python = repo_root / "core" / "python"
    application_python = repo_root / "application" / "python"

    sys.path.insert(0, str(core_python))
    sys.path.insert(0, str(application_python))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--sessions", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--log-level", default="warning")
    parser.add_argument("--max-events-global", type=int)
    parser.add_argument("--max-event-age-seconds", type=float)
    parser.add_argument("--session-save-delay-ms", type=int, default=0)
    parser.add_argument("--checkpoint-delay-ms", type=int, default=0)
    parser.add_argument("--bridge-url")
    parser.add_argument("--bridge-server-id")
    parser.add_argument("--bridge-display-name")
    parser.add_argument("--bridge-http-timeout-seconds", type=float)
    parser.add_argument("--bridge-access-token")
    parser.add_argument("--bridge-server-token")
    parser.add_argument(
        "--enable-test-control",
        action="store_true",
        help="Enable backend test-control endpoints (C1).",
    )
    args = parser.parse_args()
    if args.bridge_url and args.bridge_url == os.environ.get("BRIDGE_E2E_URL"):
        args.bridge_server_token = args.bridge_server_token or os.environ.get(
            "BRIDGE_E2E_SERVER_TOKEN"
        )
        args.bridge_access_token = args.bridge_access_token or os.environ.get(
            "BRIDGE_E2E_ACCESS_TOKEN"
        )

    _add_repo_paths()

    if args.enable_test_control:
        os.environ["AGENT_APP_TEST_CONTROL"] = "1"

    from agent_app.application_future import AgentApplication
    from agent_app.application_notifications import InMemoryApplicationNotificationStore
    from agent_app.application_owner import AgentApplicationOwner, ApplicationControl
    from agent_app.events import InMemoryEventStore

    from agent_terminal_app.__main__ import _collect_additional_dotenv_values
    from agent_terminal_app import server as server_mod
    from agent_terminal_app.bridge_client import BridgeConfig
    from agent_terminal_app.server_integration_settings import (
        DEFAULT_BRIDGE_HTTP_TIMEOUT_SECONDS,
    )

    class DelayingSessionStore:
        def __init__(self, inner: object, *, save_delay_seconds: float) -> None:
            self._inner = inner
            self._save_delay_seconds = save_delay_seconds

        def list_records(self):
            return self._inner.list_records()  # type: ignore[attr-defined]

        def get_record(self, session_id: str):
            return self._inner.get_record(session_id)  # type: ignore[attr-defined]

        def load(self, session_id: str, *, snapshot_id: str | None = None):
            return self._inner.load(  # type: ignore[attr-defined]
                session_id,
                snapshot_id=snapshot_id,
            )

        def save(self, session) -> None:
            time.sleep(self._save_delay_seconds)
            self._inner.save(session)  # type: ignore[attr-defined]

        def delete(self, session_id: str) -> None:
            self._inner.delete(session_id)  # type: ignore[attr-defined]

        def get_file_state(self, session_id: str):
            return self._inner.get_file_state(session_id)  # type: ignore[attr-defined]

        def save_backup(
            self, session, *, request_id: str, suffix: str = "tool-loop-conflict"
        ):
            return self._inner.save_backup(  # type: ignore[attr-defined]
                session,
                request_id=request_id,
                suffix=suffix,
            )

    config_path = Path(args.config).expanduser().resolve()
    sessions_root = Path(args.sessions).expanduser().resolve()
    sessions_root.mkdir(parents=True, exist_ok=True)

    event_store = InMemoryEventStore(
        max_events_global=args.max_events_global,
        max_event_age_seconds=args.max_event_age_seconds,
    )
    notification_store = InMemoryApplicationNotificationStore()

    def factory(control: ApplicationControl) -> AgentApplication:
        application = AgentApplication(
            str(config_path),
            str(sessions_root),
            event_store=event_store,
            application_notification_store=notification_store,
            # Mirror the terminal app entrypoint so TS integration tests exercise
            # normal config-adjacent and current-directory dotenv resolution.
            config_env=_collect_additional_dotenv_values(config_path),
            application_control=control,
        )
        if args.session_save_delay_ms > 0:
            application._session_store = DelayingSessionStore(  # type: ignore[attr-defined]
                application._session_store,  # type: ignore[attr-defined]
                save_delay_seconds=float(args.session_save_delay_ms) / 1000.0,
            )
        if args.checkpoint_delay_ms > 0:
            original_record_checkpoint = application.record_checkpoint

            def _delayed_record_checkpoint(
                session_id: str,
                request_id: str | None,
            ):
                time.sleep(float(args.checkpoint_delay_ms) / 1000.0)
                return original_record_checkpoint(session_id, request_id)

            application.record_checkpoint = _delayed_record_checkpoint  # type: ignore[assignment]
        return application

    server_mod.configure_application_owner(
        AgentApplicationOwner(factory, event_store=event_store)
    )
    if args.bridge_url:
        server_mod.configure_integrations(
            server_mod.ServerIntegrationRuntimeConfig(
                bridge=BridgeConfig(
                    bridge_url=args.bridge_url,
                    server_id=args.bridge_server_id or "frontend-sdk-integration",
                    display_name=args.bridge_display_name or "Frontend SDK Integration",
                    computer_name=socket.gethostname() or "localhost",
                    location=None,
                    local_http_base=f"http://{args.host}:{args.port}",
                    http_timeout_seconds=(
                        args.bridge_http_timeout_seconds
                        if args.bridge_http_timeout_seconds is not None
                        else DEFAULT_BRIDGE_HTTP_TIMEOUT_SECONDS
                    ),
                    access_token_provider=(
                        (lambda: args.bridge_access_token)
                        if args.bridge_access_token
                        else None
                    ),
                    server_token=args.bridge_server_token,
                )
            )
        )
    else:
        server_mod.configure_integrations(None)

    import uvicorn

    uvicorn.run(
        server_mod.app,
        host=args.host,
        port=int(args.port),
        log_level=args.log_level,
        access_log=False,
    )


if __name__ == "__main__":
    main()
