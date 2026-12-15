"""Authenticated counts/export/deletion. Never print recipient data."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import stat
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from operator_settings import REGION, profile_name, stack_name
from waitlist import (
    AwsStore,
    Config,
    normalize_email,
    recipient_key,
    recipient_status,
    suppression_key,
)


EXPORT_DIRECTORY = ".crystal-lattice-waitlist"


def export_active(store: AwsStore, config: Config, path: Path, now: int) -> int:
    return export_list(store, config, path, now, suppressed=False)


def export_suppressed(store: AwsStore, config: Config, path: Path, now: int) -> int:
    return export_list(store, config, path, now, suppressed=True)


def private_target(path: Path) -> Path:
    root = Path(__file__).resolve().parents[2]
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError("Choose a new file, not a symbolic link.")
    target = path.resolve()
    if target == root or root in target.parents or any(
        (parent / ".git").exists() for parent in target.parents
    ):
        raise ValueError("Choose a private destination outside the repository.")
    return target


def default_export_path(*, suppressed: bool) -> Path:
    folder = Path.home() / EXPORT_DIRECTORY
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    filename = f"suppressed-{stamp}.jsonl" if suppressed else f"active-{stamp}.txt"
    target = private_target(folder / filename)
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise ValueError("The export directory must be private and owned by the operator.")
    return target


def export_list(store: AwsStore, config: Config, path: Path, now: int, *, suppressed: bool) -> int:
    target = private_target(path)
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    count = 0
    try:
        with os.fdopen(descriptor, "w") as output:
            for record in store.records():
                if record.get("kind") != "recipient":
                    continue
                status = recipient_status(store, config, record, now)
                if (status != "active") != suppressed:
                    continue
                if suppressed:
                    marker = store.get(suppression_key(record["pk"])) or {}
                    events = {key: int(marker[key]) for key in (
                        "withdrawnAt", "automaticAt", "bouncedAt", "complainedAt",
                    ) if key in marker}
                    output.write(json.dumps({
                        "email": record["email"], "status": status, "events": events,
                    }) + "\n")
                else:
                    output.write(record["email"] + "\n")
                count += 1
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return count


def counts(store: AwsStore, config: Config, now: int) -> dict[str, int]:
    result: dict[str, int] = {}
    for record in store.records():
        if record.get("kind") != "recipient":
            continue
        status = recipient_status(store, config, record, now)
        result[status] = result.get(status, 0) + 1
        if status == "active":
            receipt = "receipt_" + record["confirmationState"]
            result[receipt] = result.get(receipt, 0) + 1
    return result


def config_from_stack(session: Any, stack: str) -> tuple[Config, str]:
    """Operators use the same automatic-withdrawal cutoff as the deployed Lambda."""
    result = session.client("cloudformation").describe_stacks(StackName=stack)["Stacks"][0]
    outputs = {item["OutputKey"]: item["OutputValue"] for item in result["Outputs"]}
    parameters = {item["ParameterKey"]: item["ParameterValue"] for item in result["Parameters"]}
    return (
        Config(outputs["TableName"], outputs["ConfigurationSetName"],
               launch_withdraw_at=int(parameters["LaunchWithdrawAt"])),
        outputs["SuppressionAlarmName"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", help="AWS profile (AWS_PROFILE or default)")
    parser.add_argument("--stack", help="CloudFormation stack (WAITLIST_STACK_NAME or crystal-lattice-mobile-waitlist)")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status", help="Show aggregate counts and the suppression alarm")
    for action, description in (
        ("export", "Export active addresses, one per line"),
        ("export-suppressed", "Export suppressed addresses and events as JSON Lines"),
    ):
        command = actions.add_parser(action, help=description)
        command.add_argument("--output", type=Path, help=f"New file outside Git (default: ~/{EXPORT_DIRECTORY}/)")
    actions.add_parser("delete", help="Remove one address (requires --profile and --stack)")
    actions.add_parser("purge-withdrawn", help="Remove suppressed addresses (requires --profile and --stack)")
    args = parser.parse_args()
    if args.action in {"delete", "purge-withdrawn"} and not (args.profile and args.stack):
        parser.error("Permanent removal requires explicit --profile and --stack before the action.")
    import boto3

    session = boto3.Session(profile_name=args.profile or profile_name(), region_name=REGION)
    config, alarm = config_from_stack(session, args.stack or stack_name())
    store = AwsStore(config.table_name, session.client("dynamodb"))
    now = int(time.time())
    if args.action == "status":
        alarms = session.client("cloudwatch").describe_alarms(AlarmNames=[alarm])["MetricAlarms"]
        print(json.dumps({"recipients": counts(store, config, now),
                          "suppressionAlarmState": alarms[0]["StateValue"] if alarms else "unavailable"},
                         sort_keys=True))
    elif args.action in {"export", "export-suppressed"}:
        suppressed = args.action == "export-suppressed"
        path = args.output or default_export_path(suppressed=suppressed)
        result: dict[str, Any] = {"exported": export_list(store, config, path, now, suppressed=suppressed)}
        if args.output is None:
            result["output"] = f"~/{EXPORT_DIRECTORY}/{path.name}"
        print(json.dumps(result))
    elif args.action == "delete":
        key = recipient_key(normalize_email(getpass.getpass("Address to permanently delete (hidden): ")))
        record = store.get(key)
        print(json.dumps({"matchingRecipients": int(record is not None)}))
        if record and input("Type DELETE to authorize permanent removal: ") == "DELETE":
            print(json.dumps({"deleted": int(store.delete(record))}))
    else:
        targets = [record for record in store.records()
                   if record.get("kind") == "recipient"
                   and recipient_status(store, config, record, now) != "active"]
        print(json.dumps({"withdrawnOrSuppressedRecipients": len(targets)}))
        if targets and input("Type PURGE to authorize permanent removal: ") == "PURGE":
            removed = sum(store.delete(record) for record in targets)
            remaining = sum(
                record.get("kind") == "recipient"
                and recipient_status(store, config, record, now) != "active"
                for record in store.records()
            )
            print(json.dumps({"deleted": removed, "remainingSuppressedRecipients": remaining}))
            return int(remaining > 0)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FileExistsError:
        raise SystemExit("Export destination exists. Choose a new file.") from None
    except (PermissionError, ValueError):
        raise SystemExit("Check your inputs and export permissions. Use a private path outside Git.") from None
    except Exception:  # noqa: BLE001 -- private CLI diagnostics must stay bounded
        print("Operation failed; recipient and AWS diagnostic details are withheld.", file=sys.stderr)
        raise SystemExit(1) from None
