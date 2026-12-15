"""Exercise the real deployment driver with a CLI recorder; never contact AWS."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "deploy.sh"


@pytest.fixture
def driver(tmp_path):
    calls = tmp_path / "calls.jsonl"
    aws = tmp_path / "aws"
    aws.write_text(Path(__file__).with_name("aws_recorder.py").read_text())
    aws.chmod(0o700)

    def run(*arguments, answers="", **values):
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("WAITLIST_", "AWS_")) and key != "ALLOW_AWS_DEPLOY"}
        env.update({
            "PATH": str(tmp_path) + os.pathsep + env["PATH"],
            "ALLOW_AWS_DEPLOY": "1", "AWS_PROFILE": "fixture",
            "WAITLIST_CHANGE_SET_NAME": "reviewed-waitlist",
            "WAITLIST_SITE_URL": "https://staging.crystallattice.dev",
            "WAITLIST_PREVIEW_ORIGIN": "", "PYTHON": sys.executable, "CLI_CALLS": str(calls),
            "CLI_TEMPLATE": str(SCRIPT.parent / ".build" / "template.json"),
        })
        if arguments:
            for key in list(env):
                if key.startswith("WAITLIST_") or key in {"ALLOW_AWS_DEPLOY", "AWS_PROFILE"}:
                    del env[key]
            env["CLI_STACK_STATUS"] = "CREATE_COMPLETE"
        for key, value in values.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        calls.unlink(missing_ok=True)
        result = subprocess.run(
            ["bash", str(SCRIPT), *arguments], env=env, input=answers,
            text=True, capture_output=True, check=False,
        )
        operations = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
        return result, operations

    return run


def test_prepare_never_executes_and_preserves_exact_staging_link_settings(driver):
    result, calls = driver()
    assert result.returncode == 0, result.stderr
    assert "Prepared only" in result.stdout
    assert not any("execute-change-set" in call for call in calls)
    preparation = next(call for call in calls if "create-change-set" in call)
    assert "ParameterKey=SiteUrl,ParameterValue=https://staging.crystallattice.dev" in preparation
    assert preparation[preparation.index("--change-set-name") + 1] == "reviewed-waitlist"


def test_promotion_keeps_existing_retention_limits_and_explicit_old_link_origin(driver):
    result, calls = driver(
        WAITLIST_CHANGE_SET_TYPE="UPDATE", WAITLIST_SITE_URL="https://crystallattice.dev",
        WAITLIST_PREVIEW_ORIGIN="https://staging.crystallattice.dev",
    )
    assert result.returncode == 0, result.stderr
    preparation = next(call for call in calls if "create-change-set" in call)
    for parameter in ["LaunchWithdrawAt", "DailySendLimit", "RouteRate", "RouteBurst"]:
        assert f"ParameterKey={parameter},UsePreviousValue=true" in preparation
    assert "ParameterKey=PreviewOrigin,ParameterValue=https://staging.crystallattice.dev" in preparation


def test_execute_uses_only_reviewed_change_set_and_does_not_rebuild_or_prepare(driver):
    result, calls = driver(WAITLIST_DEPLOY_ACTION="execute")
    assert result.returncode == 0, result.stderr
    assert not any("create-change-set" in call or "get-caller-identity" in call for call in calls)
    execution = next(call for call in calls if "execute-change-set" in call)
    assert execution[execution.index("--change-set-name") + 1] == "immutable-review-id"
    assert "sourceSha256" not in result.stdout


@pytest.mark.parametrize("values", [
    {"ALLOW_AWS_DEPLOY": None},
    {"WAITLIST_SITE_URL": "https://unapproved.example"},
    {"WAITLIST_PREVIEW_ORIGIN": "*"},
    {"WAITLIST_PREVIEW_ORIGIN": None},
])
def test_unapproved_or_incomplete_preparation_has_no_remote_calls(driver, values):
    result, calls = driver(**values)
    assert result.returncode != 0
    assert calls == []


def test_obsolete_change_set_cannot_execute(driver):
    result, calls = driver(WAITLIST_DEPLOY_ACTION="execute", CLI_CHANGE_STATUS="OBSOLETE")
    assert result.returncode != 0
    assert not any("execute-change-set" in call for call in calls)


def test_wrong_stack_type_is_rejected_before_execution(driver):
    result, calls = driver(WAITLIST_DEPLOY_ACTION="execute", CLI_STACK_STATUS="UPDATE_COMPLETE")
    assert result.returncode != 0
    assert not any("execute-change-set" in call for call in calls)


def test_status_works_after_the_review_has_disappeared(driver):
    result, calls = driver("status")
    assert result.returncode == 0, result.stderr
    assert "CREATE_COMPLETE" in result.stdout and "staging.crystallattice.dev" in result.stdout
    assert "No pending change sets" in result.stdout
    assert not any("describe-change-set" in call or "execute-change-set" in call for call in calls)


def test_identical_update_is_read_only_even_when_confirmations_are_supplied(driver):
    result, calls = driver("update", answers="PREPARE\nEXECUTE\n")
    assert result.returncode == 0, result.stderr
    assert "already matches" in result.stdout
    assert all(any(op in call for op in ("describe-stacks", "list-change-sets", "get-template")) for call in calls)


@pytest.mark.parametrize("answers,prepared", [("", False), ("EXECUTE\n", False), ("PREPARE\n", True)])
def test_update_requires_two_distinct_decisions(driver, answers, prepared):
    result, calls = driver("update", answers=answers, CLI_CHANGED="1", ALLOW_AWS_DEPLOY="1")
    assert result.returncode != 0
    assert any("create-change-set" in call for call in calls) is prepared
    assert not any("execute-change-set" in call for call in calls)


@pytest.mark.parametrize("previous", [None, "1"])
def test_routine_update_uses_previous_parameters_and_only_the_reviewed_id(driver, previous):
    result, calls = driver("update", answers="PREPARE\nEXECUTE\n", CLI_CHANGED="1", CLI_PREVIOUS=previous)
    assert result.returncode == 0, result.stderr
    create = next(call for call in calls if "create-change-set" in call)
    assert create[create.index("--change-set-type") + 1] == "UPDATE"
    for key in ("SiteUrl", "PreviewOrigin", "SenderIdentityArn", "DailySendLimit", "LaunchWithdrawAt",
                "RouteBurst", "RouteRate"):
        assert f"ParameterKey={key},UsePreviousValue=true" in create
    assert "Modify ApiFunction" in result.stdout
    execution = next(call for call in calls if "execute-change-set" in call)
    assert execution[execution.index("--change-set-name") + 1] == "immutable-review-id"
    assert any("stack-update-complete" in call for call in calls)
    assert "immutable-review-id" not in result.stdout and "arn:aws" not in result.stdout


@pytest.mark.parametrize("values", [
    {"CLI_STACK_STATUS": "ROLLBACK_COMPLETE"}, {"CLI_PROMOTE": "1"},
    {"CLI_PENDING": '[{"ChangeSetName":"different-review","ExecutionStatus":"AVAILABLE"}]'},
    {"CLI_CHANGE_STATUS": "OBSOLETE"}, {"CLI_MISSING": "1"},
])
def test_routine_update_rejects_conflicting_or_missing_review(driver, values):
    result, calls = driver("update", CLI_CHANGED="1", answers="PREPARE\nEXECUTE\n", **values)
    assert result.returncode != 0
    assert not any("execute-change-set" in call for call in calls)
    assert "Traceback" not in result.stderr and "private detail" not in result.stderr


def test_missing_legacy_review_points_to_stack_status(driver):
    result, calls = driver(WAITLIST_DEPLOY_ACTION="execute", CLI_MISSING="1")
    assert result.returncode != 0
    assert "deploy.sh status" in result.stderr and "private detail" not in result.stderr
    assert not any("execute-change-set" in call or "create-change-set" in call for call in calls)


def test_promote_changes_only_receipt_and_browser_origins(driver):
    result, calls = driver("promote", answers="PREPARE\nEXECUTE\n", CLI_PROMOTE="1")
    assert result.returncode == 0, result.stderr
    create = next(call for call in calls if "create-change-set" in call)
    assert create[create.index("--change-set-name") + 1].startswith("waitlist-promote-")
    assert sorted(arg for arg in create if "ParameterValue=" in arg) == [
        "ParameterKey=PreviewOrigin,ParameterValue=https://staging.crystallattice.dev",
        "ParameterKey=SiteUrl,ParameterValue=https://crystallattice.dev",
    ]
    for key in ("LaunchWithdrawAt", "DailySendLimit", "SenderIdentityArn", "RouteRate", "RouteBurst"):
        assert f"ParameterKey={key},UsePreviousValue=true" in create
    assert any("execute-change-set" in call and "immutable-review-id" in call for call in calls)


@pytest.mark.parametrize("values", [
    {"CLI_CHANGED": "1"}, {"CLI_ORIGIN": "http://localhost:4321"},
    {"CLI_PENDING": '[{"ChangeSetName":"waitlist-update-abc","ExecutionStatus":"AVAILABLE"}]'},
])
def test_promote_refuses_unrelated_changes(driver, values):
    result, calls = driver("promote", answers="PREPARE\nEXECUTE\n", **values)
    assert result.returncode != 0
    assert not any("create-change-set" in call or "execute-change-set" in call for call in calls)


def test_promote_checks_the_real_review_before_execution(driver):
    result, calls = driver("promote", answers="PREPARE\nEXECUTE\n")
    assert result.returncode != 0
    assert any("describe-change-set" in call for call in calls)
    assert not any("execute-change-set" in call for call in calls)


def test_promote_is_idempotent(driver):
    result, calls = driver("promote", CLI_SITE="https://crystallattice.dev")
    assert result.returncode == 0
    assert "already use production" in result.stdout
    assert not any("create-change-set" in call or "execute-change-set" in call for call in calls)


@pytest.mark.parametrize("mismatch", [None, "1"])
def test_resume_verifies_the_pending_template_and_never_recreates_it(driver, mismatch):
    pending = [{
        "ChangeSetName": "waitlist-update-existing", "ChangeSetId": "immutable-review-id",
        "Status": "CREATE_COMPLETE", "ExecutionStatus": "AVAILABLE",
    }]
    result, calls = driver(
        "update", answers="EXECUTE\n", CLI_CHANGED="1", CLI_PENDING=json.dumps(pending),
        CLI_FOREIGN_TEMPLATE=mismatch,
    )
    assert not any("create-change-set" in call for call in calls)
    assert (result.returncode == 0) is (mismatch is None)
    assert any("execute-change-set" in call for call in calls) is (mismatch is None)
