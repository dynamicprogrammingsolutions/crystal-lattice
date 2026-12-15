"""Exercise the production operator parser, stack lookup and exports using synthetic data."""

import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import boto3
import operations
import pytest
from moto import mock_aws
from waitlist import AwsStore, recipient_key

SCRIPT = Path(__file__).resolve().parents[1] / "operations.sh"


@pytest.fixture
def operator(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.delenv("WAITLIST_STACK_NAME", raising=False)
    with mock_aws():
        client = boto3.client("dynamodb", region_name="us-west-2")
        client.create_table(
            TableName="generated-table",
            BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        )
        store = AwsStore("generated-table", client)
        for address in ("one@example.com", "two@example.com"):
            store.create(
                {
                    "pk": recipient_key(address),
                    "kind": "recipient",
                    "email": address,
                    "confirmationState": "sent",
                    "revision": 1,
                    "withdrawAt": 4102444800,
                }
            )
        store.suppress(
            store.get(recipient_key("two@example.com")), "withdrawn", 1700000000
        )
        selected = {}

        class Session:
            def __init__(self, profile_name, region_name):
                selected.update(profile=profile_name, region=region_name)

            def client(self, name):
                assert name in {"dynamodb", "cloudformation", "cloudwatch"}
                return client if name == "dynamodb" else self

            def describe_stacks(self, StackName):
                selected["stack"] = StackName
                outputs = {
                    "TableName": "generated-table",
                    "ConfigurationSetName": "receipt",
                    "SuppressionAlarmName": "alarm",
                }
                return {
                    "Stacks": [
                        {
                            "Parameters": [
                                {
                                    "ParameterKey": "LaunchWithdrawAt",
                                    "ParameterValue": "0",
                                }
                            ],
                            "Outputs": [
                                {"OutputKey": key, "OutputValue": value}
                                for key, value in outputs.items()
                            ],
                        }
                    ]
                }

            def describe_alarms(self, AlarmNames):
                assert AlarmNames == ["alarm"]
                return {"MetricAlarms": [{"StateValue": "OK"}]}

        monkeypatch.setattr(boto3, "Session", Session)

        def run(*args):
            monkeypatch.setattr(sys, "argv", ["operations.sh", *args])
            assert operations.main() == 0
            out, err = capsys.readouterr()
            assert "@example.com" not in out + err
            return json.loads(out), selected

        yield run


def test_status_defaults_environment_and_flag_precedence(
    operator, monkeypatch, tmp_path
):
    result, selected = operator("status")
    assert selected == {
        "profile": "default",
        "region": "us-west-2",
        "stack": "crystal-lattice-mobile-waitlist",
    }
    assert result["recipients"] == {"active": 1, "receipt_sent": 1, "withdrawn": 1}
    assert result["suppressionAlarmState"] == "OK"
    assert not (tmp_path / ".crystal-lattice-waitlist").exists()
    monkeypatch.setenv("AWS_PROFILE", "environment-profile")
    monkeypatch.setenv("WAITLIST_STACK_NAME", "environment-stack")
    assert operator("status")[1] == {
        "profile": "environment-profile",
        "region": "us-west-2",
        "stack": "environment-stack",
    }
    assert operator("--profile", "chosen", "--stack", "other", "status")[1] == {
        "profile": "chosen",
        "region": "us-west-2",
        "stack": "other",
    }


def test_private_timestamped_exports_and_legacy_output(operator, tmp_path):
    folder = tmp_path / ".crystal-lattice-waitlist"
    first, _ = operator("export")
    second, _ = operator("export")
    denied, _ = operator("export-suppressed")
    assert (
        first["output"] != second["output"]
        and first["exported"] == second["exported"] == 1
    )
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    for result, category, suffix in [
        (first, "active", "txt"),
        (denied, "suppressed", "jsonl"),
    ]:
        path = Path(result["output"]).expanduser()
        assert path.parent == folder
        assert re.fullmatch(rf"{category}-\d{{8}}T\d{{12}}Z\.{suffix}", path.name)
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert Path(first["output"]).expanduser().read_text() == "one@example.com\n"
    assert (
        json.loads(Path(denied["output"]).expanduser().read_text())["email"]
        == "two@example.com"
    )
    target = tmp_path / "chosen.txt"
    assert operator("export", "--output", str(target))[0] == {"exported": 1}
    with pytest.raises(FileExistsError):
        operator("export", "--output", str(target))


@pytest.mark.parametrize("unsafe", ["link", "shared", "checkout"])
def test_default_exports_reject_unsafe_destinations(operator, tmp_path, unsafe):
    folder = tmp_path / ".crystal-lattice-waitlist"
    if unsafe == "link":
        folder.symlink_to(tmp_path, target_is_directory=True)
    elif unsafe == "shared":
        folder.mkdir()
        folder.chmod(0o755)
    else:
        (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError):
        operator("export")
    assert not list(tmp_path.rglob("*.txt"))


@pytest.mark.parametrize("action", ["delete", "purge-withdrawn"])
def test_destructive_operations_still_require_explicit_target(operator, action):
    with pytest.raises(SystemExit) as exc:
        operator(action)
    assert exc.value.code == 2


def test_wrapper_resolves_script_when_called_elsewhere(tmp_path):
    result = subprocess.run(
        [str(SCRIPT), "export", "--help"],
        cwd=tmp_path,
        env={**os.environ, "PYTHON": sys.executable},
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--output" in result.stdout
