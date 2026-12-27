"""Keep the issuer's OAuth diagnostics without logging the submitted grant."""

from authentik.lib.logging import get_logger_config


def _redact_tokens(record):
    # Authentik 2026.8.5 binds a raw token on failed refresh. structlog passes
    # the event dictionary to the standard logging handler before formatting.
    if isinstance(record.msg, dict):
        for field in ("token", "access_token", "refresh_token"):
            if field in record.msg:
                record.msg[field] = "[FILTERED]"
    return True


LOGGING = get_logger_config()
LOGGING.setdefault("filters", {})["bridge_credentials"] = {"()": lambda: _redact_tokens}
LOGGING["handlers"]["console"].setdefault("filters", []).append("bridge_credentials")
