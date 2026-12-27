"""Waitlist CloudFormation operations. Keep identifiers and AWS diagnostics private."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from operator_settings import REGION, profile_name, stack_name

STACK = stack_name()
PROFILE = profile_name()
SENDER = "support@dynamicprogrammingsolutions.com"
DOMAIN = SENDER.split("@")[1]
STABLE = {"CREATE_COMPLETE", "UPDATE_COMPLETE", "UPDATE_ROLLBACK_COMPLETE"}
STAGING = "https://staging.crystallattice.dev"
PRODUCTION = "https://crystallattice.dev"


def aws(service: str, *args: str) -> dict[str, Any]:
    result = subprocess.run(
        ["aws", "--profile", PROFILE, "--region", REGION, service, *args, "--output", "json"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode:
        if "ChangeSetNotFound" in result.stderr:
            raise SystemExit("Change set unavailable. Run deploy.sh status to check for a completed deployment.")
        if args[0] == "describe-stacks" and "does not exist" in result.stderr:
            raise SystemExit("No waitlist stack in this profile and region. Check AWS_PROFILE before initial setup.")
        if args[0] == "wait":
            raise SystemExit("CloudFormation wait failed. Check stack status and events before retrying.")
        raise SystemExit(f"AWS {service} {args[0]} failed. Check the selected profile and permissions.")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def cloudformation(action: str, *args: str) -> dict[str, Any]:
    return aws("cloudformation", action, "--stack-name", STACK, *args)


def current_stack() -> dict[str, Any]:
    return cloudformation("describe-stacks")["Stacks"][0]


def parameters(info: dict[str, Any], previous: dict[str, str] | None = None) -> dict[str, str]:
    values = {}
    for parameter in info.get("Parameters") or []:
        key = parameter["ParameterKey"]
        if "ParameterValue" in parameter:
            values[key] = parameter["ParameterValue"]
        elif parameter.get("UsePreviousValue") and previous and key in previous:
            values[key] = previous[key]
        else:
            raise SystemExit("Cannot verify all CloudFormation parameters. Stopping.")
    return values


def template(*args: str) -> dict[str, Any]:
    body = cloudformation("get-template", "--template-stage", "Original", *args)["TemplateBody"]
    return json.loads(body) if isinstance(body, str) else body


def verify_sender(identity: str | None) -> str:
    account = aws("sesv2", "get-account")
    sender = aws("sesv2", "get-email-identity", "--email-identity", SENDER)
    domain = aws("sesv2", "get-email-identity", "--email-identity", DOMAIN)
    if not (account["ProductionAccessEnabled"] and account["SendingEnabled"]
            and sender["VerifiedForSendingStatus"] and domain["DkimAttributes"]["Status"] == "SUCCESS"):
        raise SystemExit("Check the existing SES sender and domain before deployment.")
    prefix = f"arn:aws:ses:{REGION}:{aws('sts', 'get-caller-identity')['Account']}:identity/"
    if identity and identity not in {prefix + SENDER, prefix + DOMAIN}:
        raise SystemExit("Sender must be the approved sender or domain in the selected account.")
    return identity or prefix + SENDER


def prepare(path: Path, name: str, kind: str, inputs: list[str]) -> str:
    body = f"file://{path}"
    aws("cloudformation", "validate-template", "--template-body", body)
    tags = ["--tags", "Key=Project,Value=crystal-lattice", "Key=Component,Value=mobile-waitlist"]
    change = cloudformation(
        "create-change-set", "--change-set-name", name, "--change-set-type", kind,
        "--template-body", body, "--capabilities", "CAPABILITY_IAM", "--parameters", *inputs,
        *(tags if kind == "CREATE" else []),
    )
    change_id = change["Id"]
    aws("cloudformation", "wait", "change-set-create-complete", "--stack-name", STACK,
        "--change-set-name", change_id)
    return change_id


def review(identifier: str) -> dict[str, Any]:
    change = cloudformation("describe-change-set", "--change-set-name", identifier)
    if change["Status"] != "CREATE_COMPLETE" or change["ExecutionStatus"] != "AVAILABLE":
        raise SystemExit("Change set unavailable. Check deploy.sh status before retrying.")
    for item in change["Changes"]:
        resource = item["ResourceChange"]
        print(resource["Action"], resource["LogicalResourceId"], resource["ResourceType"],
              "replacement", resource.get("Replacement", "n/a"))
    return change


def execute(change: dict[str, Any], kind: str) -> None:
    stack = current_stack()
    allowed = {"REVIEW_IN_PROGRESS"} if kind == "CREATE" else STABLE
    if stack["StackStatus"] not in allowed or change["StackId"] != stack["StackId"]:
        raise SystemExit(f"Wrong stack or stack state for {kind}. No execution requested.")
    cloudformation("execute-change-set", "--change-set-name", change["ChangeSetId"])
    aws("cloudformation", "wait", f"stack-{kind.lower()}-complete", "--stack-name", stack["StackId"])
    result = current_stack()
    if result["StackStatus"] != f"{kind}_COMPLETE" or result.get("ChangeSetId") != change["ChangeSetId"]:
        raise SystemExit("Could not verify the deployment result. Check deploy.sh status before retrying.")
    print("Reviewed change set executed.", result["StackStatus"])


def confirm(word: str, effect: str) -> None:
    try:
        if input(f"Type {word} to {effect} or press Return to stop: ") == word:
            return
    except EOFError:
        pass
    raise SystemExit("Stopped without executing any change set.")


def routine(action: str) -> None:
    stack = current_stack()
    live = parameters(stack)
    print(STACK, REGION, stack["StackStatus"], live.get("SiteUrl", ""))
    pending = [row for row in cloudformation("list-change-sets")["Summaries"]
               if row.get("ExecutionStatus") == "AVAILABLE" or row["Status"] in {"CREATE_PENDING", "CREATE_IN_PROGRESS"}]
    print(f"Pending change sets: {len(pending)}" if pending else "No pending change sets.")
    if action == "status":
        return
    if stack["StackStatus"] not in STABLE:
        raise SystemExit("Routine updates require an existing stable stack.")
    from build import build

    path = build()
    requested = json.loads(path.read_text())
    if live.keys() != requested["Parameters"].keys():
        raise SystemExit("The parameter list changed. Use the explicit deployment procedure.")
    same_template = template() == requested
    expected = live
    effect = "create an UPDATE change set preserving all deployed parameters"
    if action == "promote":
        if not same_template:
            raise SystemExit("The templates differ. Review the code update separately before promotion.")
        if live["SiteUrl"] == PRODUCTION:
            print("Receipts already use production. No changes made.")
            return
        if live["SiteUrl"] != STAGING or live["PreviewOrigin"] not in {"", PRODUCTION, STAGING}:
            raise SystemExit("Unexpected origin settings. Review the stack before promotion.")
        expected = {**live, "SiteUrl": PRODUCTION, "PreviewOrigin": STAGING}
        effect = "prepare production receipt links and allow both production and staging"
        print(f"Receipt site: {PRODUCTION}. Additional browser origin: {STAGING}.")
    elif same_template:
        print("The deployed template already matches this checkout. No changes made.")
        return
    verify_sender(live["SenderIdentityArn"])
    prefix = f"waitlist-{action}-"
    # Hold the exact reviewed ID in memory. Never select another pending change set.
    if pending:
        if len(pending) != 1 or not pending[0]["ChangeSetName"].startswith(prefix):
            raise SystemExit("Other change sets are pending. Review them separately before updating.")
        change_id = pending[0]["ChangeSetId"]
    else:
        confirm("PREPARE", effect)
        inputs = [
            f"ParameterKey={key},UsePreviousValue=true" if value == live[key]
            else f"ParameterKey={key},ParameterValue={value}"
            for key, value in expected.items()
        ]
        change_id = prepare(path, prefix + uuid4().hex, "UPDATE", inputs)
    change = review(change_id)
    if (change["ChangeSetId"] != change_id or change["StackId"] != stack["StackId"]
            or parameters(change, live) != expected or template("--change-set-name", change_id) != requested):
        raise SystemExit("The proposed update differs from this checkout or the requested settings. Stopping.")
    confirm("EXECUTE", "apply the reviewed changes to this stack")
    execute(change, "UPDATE")


def one_off() -> None:
    if os.environ.get("ALLOW_AWS_DEPLOY") != "1":
        raise SystemExit("Use deploy.sh status or deploy.sh update. Explicit deployments require ALLOW_AWS_DEPLOY=1.")
    name = os.environ.get("WAITLIST_CHANGE_SET_NAME")
    action = os.environ.get("WAITLIST_DEPLOY_ACTION", "prepare")
    kind = os.environ.get("WAITLIST_CHANGE_SET_TYPE", "CREATE")
    if not os.environ.get("AWS_PROFILE") or not name or kind not in {"CREATE", "UPDATE"}:
        raise SystemExit("Select AWS_PROFILE, WAITLIST_CHANGE_SET_NAME and CREATE or UPDATE.")
    if action == "execute":
        execute(review(name), kind)
        return
    if action != "prepare" or "WAITLIST_PREVIEW_ORIGIN" not in os.environ:
        raise SystemExit("Select prepare or execute. Preparation requires an explicit WAITLIST_PREVIEW_ORIGIN.")
    from build import build
    from waitlist import validate_preview_origin, validate_site_url

    try:
        site = validate_site_url(os.environ.get("WAITLIST_SITE_URL", ""))
        preview = validate_preview_origin(os.environ["WAITLIST_PREVIEW_ORIGIN"])
    except ValueError:
        raise SystemExit("Choose approved website and preview origins.") from None
    path = build()
    identity = verify_sender(os.environ.get("WAITLIST_SENDER_IDENTITY_ARN"))
    inputs = [f"ParameterKey=SenderIdentityArn,ParameterValue={identity}",
              f"ParameterKey=SiteUrl,ParameterValue={site}", f"ParameterKey=PreviewOrigin,ParameterValue={preview}"]
    for key, env, default in [("DailySendLimit", "WAITLIST_DAILY_SEND_LIMIT", "100"),
                              ("LaunchWithdrawAt", "WAITLIST_LAUNCH_WITHDRAW_AT", "0")]:
        value = os.environ.get(env, default if kind == "CREATE" else None)
        setting = "UsePreviousValue=true" if value is None else f"ParameterValue={value}"
        inputs.append(f"ParameterKey={key},{setting}")
    if kind == "UPDATE":
        inputs.extend(["ParameterKey=RouteRate,UsePreviousValue=true", "ParameterKey=RouteBurst,UsePreviousValue=true"])
    review(prepare(path, name, kind, inputs))
    print("Prepared only. Obtain approval for this exact change set before execution.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="deploy.sh",
        description="Inspect, update or promote the waitlist backend. Website publication is separate.",
        epilog="See README.md for one-off creation and explicit parameter changes.",
    )
    parser.add_argument(
        "action", nargs="?", choices=("status", "update", "promote"),
        help="status reads state. update preserves settings. promote switches receipt links and retains staging.",
    )
    command = parser.parse_args().action
    if command:
        routine(command)
    else:
        one_off()
