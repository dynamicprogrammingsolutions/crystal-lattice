"""Publish the connected server's bridge-login condition through application notifications."""

import logging
import threading
from typing import Any


_KEY = "bridge_auth:server_login"
_lock = threading.RLock()


def publish_bridge_login_state(app: Any, status: str) -> None:
    if app is None:
        return
    try:
        with _lock:
            record = next(
                (
                    item
                    for item in app.list_application_notifications(
                        include_terminal=False
                    )
                    if item["key"] == _KEY
                ),
                None,
            )
            if status == "authenticated":
                if record:
                    app.resolve_application_notification(record["id"])
                return
            pending = status == "pending"
            title = (
                "Bridge sign-in in progress" if pending else "Bridge sign-in required"
            )
            if record and record["title"] == title:
                return
            body = (
                "Finish signing in in your browser."
                if pending
                else "Sign in to register this server with the bridge."
            )
            severity = "info" if pending else "warning"
            display = {
                "format": "text",
                "presentation": "banner",
                "variant": severity,
                "title": title,
                "body": body,
                "dismissible": True,
                "actions": []
                if pending
                else [
                    {
                        "kind": "invoke_ui_element",
                        "id": "sign_in",
                        "label": "Log in to bridge",
                        "plugin": "bridge_auth",
                        "element_id": "bridge_login",
                        "ui_type": "application_browser_auth",
                    }
                ],
            }
            patch = {
                "title": title,
                "body": body,
                "severity": severity,
                "display": display,
            }
            if record:
                app.update_application_notification(record["id"], patch)
            else:
                app.create_application_notification(
                    {"key": _KEY, "source": {"plugin": "bridge_auth"}, **patch}
                )
    except Exception:
        logging.getLogger(__name__).exception("Could not publish bridge login status")
