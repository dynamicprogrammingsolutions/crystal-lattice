import base64
import json
import stat
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import boto3
import build
import pytest
import waitlist as runtime
from botocore.exceptions import ClientError
from botocore.stub import Stubber
from moto import mock_aws
from operations import config_from_stack, counts, export_active
from waitlist import (
    Application,
    AwsStore,
    Config,
    MailFailure,
    SesMailer,
    Unavailable,
    digest,
    handle_api,
    normalize_email,
    recipient_key,
    year_expiry,
)


class Receipt:
    def __init__(self):
        self.messages = []
        self.failure = None
        self.before_send = None

    def send(self, email, token):
        if self.before_send:
            self.before_send()
        self.messages.append((email, token))
        if self.failure:
            raise MailFailure(self.failure == "known")


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-west-2")
    with mock_aws():
        client = boto3.client("dynamodb", region_name="us-west-2")
        client.create_table(
            TableName="waitlist-test", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        )
        clock = [1800000000]
        config = Config("waitlist-test", "test-receipt")
        store, mail = AwsStore(config.table_name, client), Receipt()
        app = Application(config, store, mail, lambda: clock[0])
        yield app, store, mail, clock


def payload(email="person@example.com"):
    return {"email": email, "consent": True, "consentVersion": "mobile-release-v1", "website": ""}


def request(body=None, path="/waitlist", **changes):
    event = {
        "headers": {"content-type": "application/json", "origin": "https://crystallattice.dev"},
        "requestContext": {"http": {"method": "POST"}},
        "rawPath": path, "body": json.dumps(payload() if body is None else body),
    }
    event.update(changes)
    return event


def notification(event, email="person@example.com"):
    field = "bouncedRecipients" if event == "Bounce" else "complainedRecipients"
    return {
        "eventType": event,
        "mail": {"tags": {"ses:configuration-set": ["test-receipt"]}},
        event.lower(): {field: [{"emailAddress": email}]},
    }


@pytest.mark.parametrize("email", [
    "", "bad", "a@localhost", "first..last@example.com", '"quoted"@example.com',
    "person@-example.com", "person@example-.com", "person@éxample.com",
    "a" * 65 + "@example.com", "a@" + "b" * 64 + ".com", 5,
])
def test_rejects_unsupported_addresses(email):
    with pytest.raises(ValueError, match="invalid email"):
        normalize_email(email)


def test_normalization_does_not_fold_aliases():
    assert normalize_email(" Person+Test@Example.COM ") == "person+test@example.com"
    assert normalize_email("first.last@example.com") != normalize_email("firstlast@example.com")


def test_receipt_idempotence_and_minimal_private_storage(setup):
    app, store, mail, clock = setup
    response = handle_api(request(payload(" Person@Example.COM ")), app)
    assert response["statusCode"] == 202
    assert json.loads(response["body"]) == {"status": "accepted"}
    assert handle_api(request(), app)["statusCode"] == 202
    assert len(mail.messages) == 1
    row = store.get(recipient_key("person@example.com"))
    assert row["email"] == "person@example.com"
    assert row["confirmationState"] == "sent"
    assert int(row["expiresAt"]) == year_expiry(clock[0])
    assert set(row) == {
        "pk", "kind", "emailHash", "email", "status", "consentVersion",
        "createdAt", "updatedAt", "expiresAt", "confirmationState", "revision",
        "attemptAt", "withdrawalTokenHash", "confirmationSentAt",
    }
    token = mail.messages[0][1]
    assert row["withdrawalTokenHash"] == digest(token)
    assert token not in json.dumps([str(record) for record in store.records()])
    assert "person@example.com" not in response["body"]


@pytest.mark.parametrize("body", [
    {}, {**payload(), "name": "not-collected"}, {**payload(), "consent": False},
    {**payload(), "consent": 1}, {**payload(), "consentVersion": "obsolete"},
    {**payload(), "website": None}, {**payload(), "email": "invalid"},
])
def test_invalid_input_never_stores_or_sends(setup, body):
    app, store, mail, _ = setup
    assert handle_api(request(body), app)["statusCode"] == 400
    assert list(store.records()) == []
    assert mail.messages == []


def test_honeypot_generic_acceptance_without_storage(setup):
    app, store, mail, _ = setup
    assert handle_api(request({**payload(), "website": "bot"}), app)["statusCode"] == 202
    assert list(store.records()) == []
    assert mail.messages == []


@pytest.mark.parametrize("event,status", [
    (request(body=["wrong"]), 400),
    (request(body={}, headers={"content-type": "text/plain"}), 415),
    (request(body={}, body_override="unused") | {"body": "{"}, 400),
    (request() | {"body": " " * 2049}, 413),
    (request() | {"body": base64.b64encode(b" " * 2049).decode(), "isBase64Encoded": True}, 413),
    (request() | {"body": "!not-base64", "isBase64Encoded": True}, 400),
    (request(path="/waitlist/admin"), 404),
    (request() | {"requestContext": {"http": {"method": "GET"}}}, 404),
    (request() | {"headers": {"content-type": "application/json", "origin": "https://unapproved.example"}}, 403),
])
def test_http_boundary_limits(setup, event, status):
    app, store, mail, _ = setup
    assert handle_api(event, app)["statusCode"] == status
    assert list(store.records()) == []
    assert mail.messages == []


def test_budget_bounds_sending_without_storing_throttled_recipient(setup):
    app, store, mail, _ = setup
    app.config = replace(app.config, daily_send_limit=1)
    assert handle_api(request(), app)["statusCode"] == 202
    assert handle_api(request(payload("next@example.com")), app)["statusCode"] == 429
    assert store.get(recipient_key("next@example.com")) is None
    assert handle_api(request(), app)["statusCode"] == 429
    assert len(mail.messages) == 1
    counter = next(row for row in store.records() if row["kind"] == "budget")
    assert set(counter) == {"pk", "kind", "expiresAt", "count"}


def test_same_revision_can_be_claimed_only_once(setup):
    app, store, mail, _ = setup
    mail.failure = "known"
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    now = int(row["retryAfter"])
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda token: store.claim(row, digest(token), now), ["first", "second"]))
    assert sorted(results) == [False, True]


@pytest.mark.parametrize("failure", ["known", "unknown"])
def test_failure_cooldown_and_ambiguous_non_retry(setup, failure):
    app, store, mail, clock = setup
    mail.failure = failure
    assert handle_api(request(), app)["statusCode"] == 503
    assert handle_api(request(), app)["statusCode"] == 202
    assert len(mail.messages) == 1
    clock[0] += 86400
    mail.failure = None
    assert handle_api(request(), app)["statusCode"] == 202
    assert len(mail.messages) == (2 if failure == "known" else 1)
    row = store.get(recipient_key("person@example.com"))
    assert row["confirmationState"] == ("sent" if failure == "known" else "ambiguous")


def test_ses_acceptance_then_storage_failure_never_resends(setup, monkeypatch):
    app, store, mail, _ = setup
    complete = store.complete
    monkeypatch.setattr(store, "complete", lambda *_: (_ for _ in ()).throw(Unavailable("storage unavailable")))
    assert handle_api(request(), app)["statusCode"] == 503
    monkeypatch.setattr(store, "complete", complete)
    assert handle_api(request(), app)["statusCode"] == 202
    assert len(mail.messages) == 1
    assert store.get(recipient_key("person@example.com"))["confirmationState"] == "sending"


def test_immediate_withdrawal_is_strongly_consistent_and_terminal(setup):
    app, store, mail, _ = setup
    app.signup(payload())
    token = mail.messages[0][1]
    response = handle_api(request({"token": token}, "/waitlist/unsubscribe"), app)
    assert response["statusCode"] == 202
    assert app.withdraw({"token": token}) == (202, "withdrawn")
    row = store.get(recipient_key("person@example.com"))
    assert row["status"] == "withdrawn"
    assert "email" not in row
    assert app.signup(payload()) == (202, "accepted")
    assert len(mail.messages) == 1
    assert app.withdraw({"token": "x" * 43}) == (202, "withdrawn")


def test_withdrawal_wins_over_send_completion(setup):
    app, store, mail, _ = setup
    mail.before_send = lambda: store.suppress(store.get(recipient_key("person@example.com")), "withdrawn", 1800000000)
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    assert row["status"] == "withdrawn"
    assert "email" not in row
    assert "confirmationSentAt" not in row


def test_suppression_events_remove_email_and_never_recreate_deleted_record(setup):
    app, store, mail, _ = setup
    app.signup(payload())
    app.notification(notification("Bounce"))
    app.notification(notification("Complaint"))
    app.notification(notification("Bounce"))
    row = store.get(recipient_key("person@example.com"))
    assert row["status"] == "complained"
    assert "email" not in row
    assert app.signup(payload()) == (202, "accepted")
    assert len(mail.messages) == 1
    assert store.delete(row)
    app.notification(notification("Complaint"))
    assert store.get(row["pk"]) is None


def test_wrong_configuration_set_is_not_processed(setup):
    app, _, _, _ = setup
    message = notification("Bounce")
    message["mail"]["tags"]["ses:configuration-set"] = ["unrelated"]
    with pytest.raises(ValueError, match="unexpected configuration set"):
        app.notification(message)


def test_sns_wrapper_checks_topic_and_withholds_event_details(setup, monkeypatch):
    app, _, _, _ = setup
    monkeypatch.setattr(runtime, "_application", app)
    monkeypatch.setenv("SUPPRESSION_TOPIC_ARN", "owned-topic")
    event = {"Records": [{"EventSource": "aws:sns", "Sns": {
        "TopicArn": "wrong-topic", "Message": "private event body",
    }}]}
    with pytest.raises(RuntimeError, match="^suppression processing failed$"):
        runtime.suppression_handler(event, None)
    app.signup(payload())
    event["Records"][0]["Sns"] = {"TopicArn": "owned-topic", "Message": json.dumps(notification("Bounce"))}
    runtime.suppression_handler(event, None)


def test_expiry_and_launch_cutoff_exclude_sending_and_export(setup, tmp_path):
    app, store, mail, clock = setup
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    clock[0] = int(row["expiresAt"])
    app.signup(payload())
    assert len(mail.messages) == 1
    output = tmp_path / "list"
    assert export_active(store, app.config, output, clock[0]) == 0
    assert counts(store, app.config, clock[0]) == {"expired": 1}
    app.config = replace(app.config, launch_delete_at=clock[0] - 1)
    assert app.signup(payload("other@example.com")) == (202, "accepted")
    assert store.get(recipient_key("other@example.com")) is None


def test_private_export_excludes_suppressed_and_refuses_repository_and_overwrite(setup, tmp_path):
    app, store, _, clock = setup
    app.signup(payload())
    app.signup(payload("suppressed@example.com"))
    app.notification(notification("Complaint", "suppressed@example.com"))
    destination = tmp_path / "private-list"
    assert export_active(store, app.config, destination, clock[0]) == 1
    assert destination.read_text() == "person@example.com\n"
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    with pytest.raises(FileExistsError):
        export_active(store, app.config, destination, clock[0])
    with pytest.raises(ValueError, match="outside the repository"):
        export_active(store, app.config, Path(__file__).parent / "forbidden-export", clock[0])


def test_stale_operator_delete_cannot_delete_a_new_revision(setup):
    app, store, _, clock = setup
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    store.suppress(row, "withdrawn", clock[0])
    assert not store.delete(row)
    assert store.get(row["pk"])["status"] == "withdrawn"


def test_operator_counts_make_ambiguous_receipts_visible_without_addresses(setup):
    app, store, mail, clock = setup
    mail.failure = "unknown"
    app.signup(payload())
    assert counts(store, app.config, clock[0]) == {"active": 1, "receipt_ambiguous": 1}


def test_send_checks_current_time_after_claim(setup, monkeypatch):
    app, store, mail, clock = setup
    app.config = replace(app.config, launch_delete_at=clock[0] + 5)
    claim = store.claim
    def delayed_claim(*args):
        result = claim(*args)
        clock[0] += 10
        return result
    monkeypatch.setattr(store, "claim", delayed_claim)
    assert app.signup(payload()) == (202, "accepted")
    assert mail.messages == []


def test_export_also_refuses_another_checkout(setup, tmp_path):
    app, store, _, clock = setup
    checkout = tmp_path / "other-checkout"
    subprocess.run(["git", "init", str(checkout)], capture_output=True, check=True)
    with pytest.raises(ValueError, match="outside the repository"):
        export_active(store, app.config, checkout / "private-list", clock[0])
    assert not (checkout / "private-list").exists()


def test_operator_export_reads_deployed_launch_cutoff(setup, tmp_path):
    app, store, _, clock = setup
    app.signup(payload())
    client = boto3.client("cloudformation", region_name="us-west-2")
    class Session:
        def client(self, name):
            assert name == "cloudformation"
            return client
    with Stubber(client) as stub:
        stub.add_response("describe_stacks", {"Stacks": [{
            "StackName": "fixture", "CreationTime": datetime.now(timezone.utc),
            "StackStatus": "CREATE_COMPLETE",
            "Parameters": [{"ParameterKey": "LaunchDeleteAt", "ParameterValue": str(clock[0] - 1)}],
            "Outputs": [
                {"OutputKey": "TableName", "OutputValue": "waitlist-test"},
                {"OutputKey": "ConfigurationSetName", "OutputValue": "test-receipt"},
                {"OutputKey": "SuppressionAlarmName", "OutputValue": "test-alarm"},
            ],
        }]}, {"StackName": "fixture"})
        policy, alarm = config_from_stack(Session(), "fixture")
        assert alarm == "test-alarm"
        assert export_active(store, policy, tmp_path / "expired-launch-list", clock[0]) == 0
        stub.assert_no_pending_responses()


def test_leap_day_retention_is_twelve_calendar_months():
    start = int(datetime(2028, 2, 29, tzinfo=timezone.utc).timestamp())
    assert datetime.fromtimestamp(year_expiry(start), timezone.utc) == datetime(2029, 2, 28, tzinfo=timezone.utc)


def test_sdk_exception_details_are_not_in_http_response(setup, monkeypatch, capsys):
    app, store, _, _ = setup
    monkeypatch.setattr(store.client, "get_item", lambda **_: (_ for _ in ()).throw(
        ClientError({"Error": {"Code": "Unavailable", "Message": "private recipient and token"}}, "GetItem")
    ))
    response = handle_api(request(), app)
    assert response["body"] == '{"status":"service_unavailable"}'
    assert "private" not in response["body"]
    assert capsys.readouterr() == ("", "")


def test_ses_sdk_uses_plain_receipt_and_explicit_configuration_set(setup):
    app, _, _, _ = setup
    client = boto3.client("ses", region_name="us-west-2")
    mailer = SesMailer(app.config, client)
    with Stubber(client) as stub:
        # Validate the production request's public boundary without sending mail.
        def inspect(params, **_):
            assert params["ConfigurationSetName"] == "test-receipt"
            assert params["ReplyToAddresses"] == ["support@dynamicprogrammingsolutions.com"]
            assert set(params["Message"]["Body"]) == {"Text"}
            assert "/waitlist/withdraw/#" in params["Message"]["Body"]["Text"]["Data"]
        client.meta.events.register("before-parameter-build.ses.SendEmail", inspect)
        stub.add_response("send_email", {"MessageId": "test-message"})
        mailer.send("person@example.com", "x" * 43)
        stub.assert_no_pending_responses()


def test_production_ses_client_disables_ambiguous_sdk_retries(setup):
    app, _, _, _ = setup
    mailer = SesMailer(app.config)
    assert mailer.client.meta.config.retries["total_max_attempts"] == 1


def test_packaged_template_is_bounded_and_preserves_public_security_boundary():
    output = build.build()
    template = json.loads(output.read_text())
    assert len(output.read_bytes()) <= 51200
    code = template["Mappings"]["RuntimeSource"]["Python"]["Code"]
    assert code != "BUILD_REQUIRED"
    assert "def api_handler" in code and "def suppression_handler" in code
    assert template["Resources"]["Table"]["DeletionPolicy"] == "Retain"
    assert template["Resources"]["Table"]["Properties"]["DeletionProtectionEnabled"] is True
    assert {resource["Properties"]["RouteKey"] for resource in template["Resources"].values()
            if resource["Type"] == "AWS::ApiGatewayV2::Route"} == {
                "POST /waitlist", "POST /waitlist/unsubscribe"
            }
    assert not any(resource["Type"] == "AWS::SES::EmailIdentity" for resource in template["Resources"].values())