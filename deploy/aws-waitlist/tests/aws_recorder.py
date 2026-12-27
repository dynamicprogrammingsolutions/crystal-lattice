#!/usr/bin/env python3
"""Run as a standalone AWS CLI double in the private test directory."""

import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
env = os.environ
calls = Path(env["CLI_CALLS"])
with calls.open("a") as output:
    output.write(json.dumps(args) + "\n")
account = str(10**11 + 7)
identity = f"arn:aws:ses:us-west-2:{account}:identity/support@dynamicprogrammingsolutions.com"
inputs = {
    "SiteUrl": env.get("CLI_SITE", "https://staging.crystallattice.dev"),
    "PreviewOrigin": env.get("CLI_ORIGIN", ""),
    "SenderIdentityArn": identity, "DailySendLimit": "50", "LaunchWithdrawAt": "1234567890",
    "RouteRate": "2", "RouteBurst": "3",
}
params = [{"ParameterKey": k, "ParameterValue": v} for k, v in inputs.items()]
response = {}
if "get-account" in args:
    response = {"ProductionAccessEnabled": True, "SendingEnabled": True}
elif "get-caller-identity" in args:
    response = {"Account": account}
elif "get-email-identity" in args:
    response = {"VerifiedForSendingStatus": True, "DkimAttributes": {"Status": "SUCCESS"}}
elif "describe-stacks" in args:
    status = env.get("CLI_STACK_STATUS", "REVIEW_IN_PROGRESS")
    if "execute-change-set" in calls.read_text():
        status = "CREATE_COMPLETE" if status == "REVIEW_IN_PROGRESS" else "UPDATE_COMPLETE"
    response = {"Stacks": [{
        "StackId": "fixture-stack", "StackStatus": status,
        "Parameters": params, "ChangeSetId": "immutable-review-id",
    }]}
elif "get-template" in args:
    template = json.loads(Path(env["CLI_TEMPLATE"]).read_text())
    if "--change-set-name" not in args and env.get("CLI_CHANGED"):
        template["Description"] = "Older package"
    if "--change-set-name" in args and env.get("CLI_FOREIGN_TEMPLATE"):
        template["Description"] = "Unrelated update"
    response = {"TemplateBody": json.dumps(template)}
elif "list-change-sets" in args:
    response = {"Summaries": json.loads(env.get("CLI_PENDING", "[]"))}
elif "create-change-set" in args:
    response = {"Id": "immutable-review-id"}
elif "describe-change-set" in args:
    if env.get("CLI_MISSING"):
        raise SystemExit("ChangeSetNotFound (private detail)")
    if env.get("CLI_PROMOTE"):
        params[0]["ParameterValue"] = "https://crystallattice.dev"
        params[1]["ParameterValue"] = "https://staging.crystallattice.dev"
    if env.get("CLI_PREVIOUS"):
        params = [{"ParameterKey": key, "UsePreviousValue": True} for key in inputs]
    response = {
        "StackId": "fixture-stack", "ChangeSetId": "immutable-review-id", "Status": "CREATE_COMPLETE",
        "ExecutionStatus": env.get("CLI_CHANGE_STATUS", "AVAILABLE"), "Parameters": params,
        "Changes": [{"ResourceChange": {
            "LogicalResourceId": "ApiFunction", "ResourceType": "AWS::Lambda::Function", "Action": "Modify",
        }}],
    }
elif not any(action in args for action in ("wait", "execute-change-set", "validate-template")):
    raise SystemExit("Unexpected CLI operation.")
print(json.dumps(response))
