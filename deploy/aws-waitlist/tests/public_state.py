"""Private configuration input; emit only bounded state for hosted browser checks."""

from __future__ import annotations

import json
import stat
import sys
import time
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from operations import config_from_stack
from waitlist import (
    AwsStore,
    normalize_email,
    recipient_key,
    recipient_status,
    suppression_key,
)


def inspect(path: Path) -> dict:
    root = Path(__file__).resolve().parents[3]
    path = path.resolve()
    if root in path.parents or any((parent / ".git").exists() for parent in path.parents) or (
        stat.S_IMODE(path.stat().st_mode) & 0o077
    ):
        raise ValueError("Private config must be outside the repository and mode 0600.")
    config = json.loads(path.read_text())
    session = boto3.Session(profile_name=config["profile"], region_name="us-west-2")
    policy, _ = config_from_stack(session, config["stack"])
    store = AwsStore(policy.table_name, session.client("dynamodb"))
    email = normalize_email(config["email"])
    row = store.get(recipient_key(email))
    if not row:
        return {"exists": False}
    status = recipient_status(store, policy, row, int(time.time()))
    return {
        "exists": True, "status": status,
        "confirmationState": row["confirmationState"], "hasEmail": "email" in row,
        "emailMatches": row.get("email") == email,
        "activeForExport": status == "active",
        "hasSuppression": store.get(suppression_key(row["pk"])) is not None,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(inspect(Path(sys.argv[1]))))
    except Exception:  # noqa: BLE001 -- never print raw config, recipient or SDK diagnostics
        print("Private hosted-state check failed.", file=sys.stderr)
        raise SystemExit(1) from None