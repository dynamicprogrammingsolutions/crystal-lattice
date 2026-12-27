import base64
import json
import stat
import subprocess
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import boto3
import build
import operations
import pytest
import waitlist as runtime
from botocore.exceptions import ClientError
from botocore.stub import Stubber
from moto import mock_aws
from operations import config_from_stack, counts, export_active, export_suppressed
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
    recipient_status,
    suppression_key,
    validate_preview_origin,
    validate_site_url,
    year_withdrawal,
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


@pytest.mark.parametrize("site", ["https://crystallattice.dev", "https://staging.crystallattice.dev"])
def test_receipt_site_and_default_origin_stay_in_same_channel(monkeypatch, site):
    monkeypatch.setenv("TABLE_NAME", "fixture")
    monkeypatch.setenv("CONFIGURATION_SET", "fixture")
    monkeypatch.setenv("SITE_URL", site)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    config = Config.from_env()
    assert config.site_url == site
    assert config.allowed_origins == (site,)
    assert validate_site_url(site) == site
    assert validate_preview_origin(site) == site


@pytest.mark.parametrize("origin", [
    "https://staging.crystallattice.dev.example.com", "https://other.example.com",
    "https://user:secret@staging.crystallattice.dev", "*", "null",
    "https://staging.crystallattice.dev/path", "https://staging.crystallattice.dev?query=1",
    "http://127.0.0.1:99999", "http://localhost:1234/path", "http://localhost:1234?query=1",
])
def test_unapproved_preview_origin_is_rejected(origin):
    with pytest.raises(ValueError):
        validate_preview_origin(origin)


def test_only_explicit_loopback_origins_can_supplement_approved_receipt_site(monkeypatch):
    assert validate_preview_origin("http://127.0.0.1:4186") == "http://127.0.0.1:4186"
    assert validate_preview_origin("http://localhost:4186") == "http://localhost:4186"
    monkeypatch.setenv("TABLE_NAME", "fixture")
    monkeypatch.setenv("CONFIGURATION_SET", "fixture")
    monkeypatch.setenv("SITE_URL", "https://staging.crystallattice.dev")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://crystallattice.dev")
    with pytest.raises(ValueError, match="receipt origin"):
        Config.from_env()
    with pytest.raises(ValueError):
        validate_site_url("http://localhost:4186")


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
    assert int(row["withdrawAt"]) == year_withdrawal(clock[0])
    assert set(row) == {
        "pk", "kind", "emailHash", "email", "consentVersion",
        "createdAt", "updatedAt", "withdrawAt", "confirmationState", "revision",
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
    assert set(counter) == {"pk", "kind", "count"}


def test_rejected_stale_revision_cannot_roll_back_a_successful_claim(setup):
    app, store, mail, _ = setup
    mail.failure = "known"
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    now = int(row["retryAfter"])
    assert store.claim(row, digest("first"), now)
    winner = store.get(row["pk"])
    assert not store.claim(row, digest("second"), now)
    assert store.get(row["pk"]) == winner
    assert store.get("token#" + digest("first"))["recipientKey"] == row["pk"]
    assert store.get("token#" + digest("second")) is None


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


def test_immediate_withdrawal_is_separate_preserves_original_and_is_terminal(setup):
    app, store, mail, clock = setup
    app.signup(payload())
    original = store.get(recipient_key("person@example.com"))
    token = mail.messages[0][1]
    response = handle_api(request({"token": token}, "/waitlist/unsubscribe"), app)
    assert response["statusCode"] == 202
    assert app.withdraw({"token": token}) == (202, "withdrawn")
    row = store.get(recipient_key("person@example.com"))
    assert row == original
    marker = store.get(suppression_key(row["pk"]))
    assert marker["withdrawnAt"] == clock[0]
    assert marker["recipientKey"] == row["pk"]
    assert "email" not in marker and "expiresAt" not in marker
    assert recipient_status(store, app.config, row, clock[0]) == "withdrawn"
    assert app.signup(payload()) == (202, "accepted")
    assert len(mail.messages) == 1
    assert app.withdraw({"token": "x" * 43}) == (202, "withdrawn")


def test_withdrawal_wins_over_send_completion(setup):
    app, store, mail, _ = setup
    mail.before_send = lambda: store.suppress(store.get(recipient_key("person@example.com")), "withdrawn", 1800000000)
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    assert store.get(suppression_key(row["pk"]))["withdrawnAt"] == 1800000000
    assert row["email"] == "person@example.com"
    assert "confirmationSentAt" not in row


def test_suppression_events_preserve_original_and_never_recreate_deleted_record(setup):
    app, store, mail, clock = setup
    app.signup(payload())
    original = store.get(recipient_key("person@example.com"))
    app.notification(notification("Bounce"))
    app.notification(notification("Complaint"))
    app.notification(notification("Bounce"))
    row = store.get(recipient_key("person@example.com"))
    assert row == original
    marker = store.get(suppression_key(row["pk"]))
    assert marker["complainedAt"] == clock[0]
    assert marker["bouncedAt"] == clock[0]
    assert recipient_status(store, app.config, row, clock[0]) == "complained"
    assert app.signup(payload()) == (202, "accepted")
    assert len(mail.messages) == 1
    assert store.delete(row)
    app.notification(notification("Complaint"))
    assert store.get(row["pk"]) is None
    assert store.get(suppression_key(row["pk"])) is None
    assert store.get("token#" + row["withdrawalTokenHash"]) is None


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


def test_deadline_withdraws_without_deletion_before_scheduled_job(setup, tmp_path):
    app, store, mail, clock = setup
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    clock[0] = int(row["withdrawAt"])
    app.signup(payload())
    assert len(mail.messages) == 1
    output = tmp_path / "list"
    assert export_active(store, app.config, output, clock[0]) == 0
    assert counts(store, app.config, clock[0]) == {"withdrawn": 1}
    assert store.get(row["pk"]) == row
    assert store.get(suppression_key(row["pk"])) is None
    app.automatic_withdrawals()
    assert store.get(row["pk"]) == row
    assert store.get(suppression_key(row["pk"]))["automaticAt"] == clock[0]
    assert "expiresAt" not in row
    app.config = replace(app.config, launch_withdraw_at=clock[0] - 1)
    assert app.signup(payload("other@example.com")) == (202, "accepted")
    assert store.get(recipient_key("other@example.com")) is None


@pytest.mark.parametrize("launch_cutoff", [False, True])
def test_scheduled_withdrawal_keeps_original_and_separate_entry_until_operator_deletes(
    setup, monkeypatch, launch_cutoff,
):
    app, store, mail, clock = setup
    app.signup(payload())
    original = store.get(recipient_key("person@example.com"))
    if launch_cutoff:
        app.config = replace(app.config, launch_withdraw_at=clock[0] + 1)
        clock[0] += 1
    else:
        clock[0] = int(original["withdrawAt"])
    monkeypatch.setattr(runtime, "_application", app)
    monkeypatch.setenv("WITHDRAWAL_RULE_ARN", "owned-rule")
    event = {"source": "aws.events", "detail-type": "Scheduled Event", "resources": ["owned-rule"]}
    runtime.suppression_handler(event, None)
    marker = store.get(suppression_key(original["pk"]))
    assert marker["automaticAt"] == clock[0]
    assert store.get(original["pk"]) == original
    runtime.suppression_handler(event, None)
    assert store.get(suppression_key(original["pk"])) == marker
    clock[0] += 10 * 365 * 86400
    app.automatic_withdrawals()
    assert store.get(original["pk"]) == original
    assert store.get(suppression_key(original["pk"])) == marker
    assert store.get("token#" + original["withdrawalTokenHash"]) is not None
    # The issued link continues to work; it records explicit withdrawal separately.
    assert app.withdraw({"token": mail.messages[0][1]}) == (202, "withdrawn")
    assert store.get(original["pk"]) == original
    assert store.get(suppression_key(original["pk"]))["withdrawnAt"] == clock[0]
    assert app.signup(payload()) == (202, "accepted")
    assert len(mail.messages) == 1


def test_scheduled_handler_rejects_unowned_rule_without_touching_data(setup, monkeypatch):
    app, store, _, clock = setup
    app.signup(payload())
    original = store.get(recipient_key("person@example.com"))
    clock[0] = int(original["withdrawAt"])
    monkeypatch.setattr(runtime, "_application", app)
    monkeypatch.setenv("WITHDRAWAL_RULE_ARN", "owned-rule")
    with pytest.raises(RuntimeError, match="^suppression processing failed$"):
        runtime.suppression_handler({
            "source": "aws.events", "detail-type": "Scheduled Event", "resources": ["other-rule"],
        }, None)
    assert store.get(original["pk"]) == original
    assert store.get(suppression_key(original["pk"])) is None


def test_suppressed_export_is_separate_private_and_operator_deletion_clears_all_links(setup, tmp_path):
    app, store, mail, clock = setup
    app.signup(payload())
    app.signup(payload("other@example.com"))
    original = store.get(recipient_key("person@example.com"))
    app.withdraw({"token": mail.messages[0][1]})
    destination = tmp_path / "suppressed-list"
    assert export_suppressed(store, app.config, destination, clock[0]) == 1
    assert json.loads(destination.read_text()) == {
        "email": "person@example.com", "status": "withdrawn", "events": {"withdrawnAt": clock[0]},
    }
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    assert store.get(original["pk"]) == original
    assert store.delete(original)
    assert store.get(original["pk"]) is None
    assert store.get(suppression_key(original["pk"])) is None
    assert store.get("token#" + original["withdrawalTokenHash"]) is None
    assert store.get(recipient_key("other@example.com")) is not None


def test_withdrawn_purge_requires_operator_confirmation_and_keeps_active_entries(
    setup, monkeypatch, capsys,
):
    app, store, mail, _ = setup
    app.signup(payload())
    app.signup(payload("other@example.com"))
    app.withdraw({"token": mail.messages[0][1]})
    class Session:
        def client(self, name):
            assert name == "dynamodb"
            return store.client
    monkeypatch.setattr(boto3, "Session", lambda **_: Session())
    monkeypatch.setattr(operations, "config_from_stack", lambda *_: (app.config, "owned-alarm"))
    monkeypatch.setattr("sys.argv", ["operations", "--profile", "fixture", "--stack", "fixture", "purge-withdrawn"])
    monkeypatch.setattr("builtins.input", lambda _: "NO")
    assert operations.main() == 0
    assert store.get(recipient_key("person@example.com")) is not None
    monkeypatch.setattr("builtins.input", lambda _: "PURGE")
    assert operations.main() == 0
    assert store.get(recipient_key("person@example.com")) is None
    assert store.get(suppression_key(recipient_key("person@example.com"))) is None
    assert store.get(recipient_key("other@example.com")) is not None
    assert "person@example.com" not in capsys.readouterr().out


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
    app, store, mail, _ = setup
    mail.failure = "known"
    app.signup(payload())
    row = store.get(recipient_key("person@example.com"))
    assert store.claim(row, digest("new-attempt"), int(row["retryAfter"]))
    assert not store.delete(row)
    assert store.get(row["pk"])["withdrawalTokenHash"] == digest("new-attempt")


def test_operator_counts_make_ambiguous_receipts_visible_without_addresses(setup):
    app, store, mail, clock = setup
    mail.failure = "unknown"
    app.signup(payload())
    assert counts(store, app.config, clock[0]) == {"active": 1, "receipt_ambiguous": 1}


def test_send_checks_current_time_after_claim(setup, monkeypatch):
    app, store, mail, clock = setup
    app.config = replace(app.config, launch_withdraw_at=clock[0] + 5)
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


def test_operator_export_reads_deployed_launch_withdrawal_cutoff(setup, tmp_path):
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
            "Parameters": [{"ParameterKey": "LaunchWithdrawAt", "ParameterValue": str(clock[0] - 1)}],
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


def test_leap_day_automatic_withdrawal_is_twelve_calendar_months():
    start = int(datetime(2028, 2, 29, tzinfo=timezone.utc).timestamp())
    assert datetime.fromtimestamp(year_withdrawal(start), timezone.utc) == datetime(2029, 2, 28, tzinfo=timezone.utc)


def test_sdk_exception_details_are_not_in_http_response(setup, monkeypatch, capsys):
    app, store, _, _ = setup
    monkeypatch.setattr(store.client, "get_item", lambda **_: (_ for _ in ()).throw(
        ClientError({"Error": {"Code": "Unavailable", "Message": "private recipient and token"}}, "GetItem")
    ))
    response = handle_api(request(), app)
    assert response["body"] == '{"status":"service_unavailable"}'
    assert "private" not in response["body"]
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("site", ["https://crystallattice.dev", "https://staging.crystallattice.dev"])
def test_ses_sdk_uses_plain_receipt_and_explicit_configuration_set(setup, site):
    app, _, _, _ = setup
    client = boto3.client("ses", region_name="us-west-2")
    mailer = SesMailer(replace(app.config, site_url=site), client)
    with Stubber(client) as stub:
        # Validate the production request's public boundary without sending mail.
        def inspect(params, **_):
            assert params["ConfigurationSetName"] == "test-receipt"
            assert params["ReplyToAddresses"] == ["support@dynamicprogrammingsolutions.com"]
            assert set(params["Message"]["Body"]) == {"Text"}
            assert f"{site}/waitlist/withdraw/#" in params["Message"]["Body"]["Text"]["Data"]
            assert f"Privacy policy: {site}/privacy/" in params["Message"]["Body"]["Text"]["Data"]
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
    assert "TimeToLiveSpecification" not in template["Resources"]["Table"]["Properties"]
    assert "LaunchDeleteAt" not in template["Parameters"]
    assert template["Resources"]["AutomaticWithdrawals"]["Properties"]["ScheduleExpression"] == "rate(1 day)"
    assert len(template["Resources"]) == 23
    assert {resource["Properties"]["RouteKey"] for resource in template["Resources"].values()
            if resource["Type"] == "AWS::ApiGatewayV2::Route"} == {
                "POST /waitlist", "POST /waitlist/unsubscribe"
            }
    assert not any(resource["Type"] == "AWS::SES::EmailIdentity" for resource in template["Resources"].values())

def test_http_api_supplies_required_create_api_inputs():
    # CloudFormation's schema also permits imports from OpenAPI, but this stack
    # creates an API directly. Check the service's CreateApi contract.
    from botocore.session import Session

    properties = json.loads(build.build().read_text())["Resources"]["HttpApi"]["Properties"]
    shape = Session().get_service_model("apigatewayv2").operation_model("CreateApi").input_shape
    for required in shape.required_members:
        assert properties.get(required), f"Missing API Gateway CreateApi input: {required}"


def test_receipt_role_covers_only_the_sender_and_its_ses_configuration_set():
    resources = json.loads(build.build().read_text())["Resources"]
    config = resources["ApiFunction"]["Properties"]["Environment"]["Variables"]["CONFIGURATION_SET"]
    assert config == {"Ref": "ConfigurationSet"}
    policies = resources["ApiRole"]["Properties"]["Policies"]
    grants = [statement for policy in policies for statement in policy["PolicyDocument"]["Statement"]
              if statement["Action"] == "ses:SendEmail"]
    assert len(grants) == 1
    assert grants[0]["Resource"] == [
        {"Ref": "SenderIdentityArn"},
        {"Fn::Sub": "arn:${AWS::Partition}:ses:${AWS::Region}:${AWS::AccountId}:configuration-set/${ConfigurationSet}"},
    ]
    assert grants[0]["Condition"] == {
        "StringEquals": {"ses:FromAddress": "support@dynamicprogrammingsolutions.com"}
    }


@pytest.mark.parametrize("code", ["AccessDenied", "AccessDeniedException"])
def test_explicit_ses_denial_is_a_known_rejection_without_identifying_logs(setup, caplog, code):
    app, store, _, clock = setup
    client = boto3.client("ses", region_name="us-west-2")
    app.mailer = SesMailer(app.config, client)
    with Stubber(client) as stub:
        stub.add_client_error("send_email", service_error_code=code, http_status_code=403,
                              service_message="private SDK detail for person@example.com")
        response = handle_api(request(), app)
        assert response["statusCode"] == 503
        assert response["body"] == '{"status":"service_unavailable"}'
        row = store.get(recipient_key("person@example.com"))
        assert row["confirmationState"] == "failed"
        assert row["retryAfter"] == clock[0] + 86400
        assert "SES receipt authorization denied" in caplog.text
        assert "private SDK detail" not in caplog.text and "person@example.com" not in caplog.text
        assert app.signup(payload()) == (202, "accepted")
        stub.assert_no_pending_responses()
