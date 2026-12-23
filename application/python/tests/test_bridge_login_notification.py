"""The bridge sign-in notification a server publishes for its clients."""

from __future__ import annotations

from typing import Any

from agent_terminal_app.bridge_login_notification import publish_bridge_login_state


class App:
    """An application with an in-memory notification store, or without one."""

    def __init__(self, *, with_store: bool = True) -> None:
        self.with_store = with_store
        self.records: list[dict[str, Any]] = []
        self.calls: list[str] = []
        self._next = 1

    def _require(self) -> None:
        if not self.with_store:
            raise RuntimeError("Application notifications require an injected store")

    def list_application_notifications(
        self, include_terminal: bool = True
    ) -> list[dict[str, Any]]:
        self._require()
        return [dict(record) for record in self.records]

    def create_application_notification(self, patch: dict[str, Any]) -> dict[str, Any]:
        self._require()
        self.calls.append("create")
        stored = {key: value for key, value in patch.items() if key != "display"}
        record = {"id": self._next, **stored}
        if "display" in patch:
            record["display"] = patch["display"]
        self._next += 1
        self.records.append(record)
        return dict(record)

    def update_application_notification(
        self, identifier: int, patch: dict[str, Any]
    ) -> None:
        self._require()
        self.calls.append("update")
        for record in self.records:
            if record["id"] == identifier:
                record.update(patch)


def test_a_process_without_a_notification_store_has_nobody_to_notify(caplog) -> None:
    app = App(with_store=False)
    with caplog.at_level("ERROR"):
        publish_bridge_login_state(app, "sign_in_required")
        publish_bridge_login_state(app, "pending")
        publish_bridge_login_state(app, "authenticated")
    assert app.calls == []
    # Quietly: there is nothing wrong, there is nobody to tell.
    assert [record for record in caplog.records if record.levelname == "ERROR"] == []


def test_a_server_asks_for_the_sign_in_and_changes_the_notice_with_the_state() -> None:
    app = App()
    publish_bridge_login_state(app, "sign_in_required")
    publish_bridge_login_state(app, "sign_in_required")
    assert app.calls == ["create"]
    record = app.records[0]
    assert record["key"] == "bridge_auth:server_login"
    assert record["title"] == "Bridge sign-in required"
    assert record["severity"] == "warning"
    assert record["display"]["actions"][0]["label"] == "Log in to bridge"

    publish_bridge_login_state(app, "pending")
    assert app.calls == ["create", "update"]
    assert app.records[0]["title"] == "Bridge sign-in in progress"
    assert app.records[0]["display"]["actions"] == []


def test_no_application_means_nothing_to_publish() -> None:
    publish_bridge_login_state(None, "sign_in_required")
