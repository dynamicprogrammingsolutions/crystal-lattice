"""Minimal waitlist runtime. Never log events, recipients, tokens or SDK errors."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import secrets
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

from botocore.exceptions import BotoCoreError, ClientError

CONSENT_VERSION = "mobile-release-v1"
MAX_BODY_BYTES = 2048
SITE_ORIGINS = ("https://crystallattice.dev", "https://staging.crystallattice.dev")
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
EMAIL_RE = re.compile(
    r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$"
)


class Unavailable(Exception):
    """A bounded operational failure with no private diagnostic content."""


class Capacity(Exception):
    """The aggregate sending budget is exhausted."""


class MailFailure(Exception):
    def __init__(self, definitely_rejected: bool):
        super().__init__("receipt unavailable")
        self.definitely_rejected = definitely_rejected


def validate_site_url(value: str) -> str:
    if value not in SITE_ORIGINS:
        raise ValueError("Select an approved production or staging receipt origin.")
    return value


def validate_preview_origin(value: str) -> str:
    if not value or value in SITE_ORIGINS:
        return value
    parsed = urlsplit(value)
    if (
        parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}
        and not parsed.username and not parsed.password and not parsed.path
        and not parsed.query and not parsed.fragment and parsed.port
    ):
        return value
    raise ValueError("Select an approved website origin or explicit loopback test origin.")


def normalize_email(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid email")  # noqa: TRY004 -- one bounded validation category
    email = value.strip().lower()
    if (
        not email.isascii()
        or len(email) > 254
        or len(email.partition("@")[0]) > 64
        or not EMAIL_RE.fullmatch(email)
        or any(len(label) > 63 for label in email.partition("@")[2].split("."))
    ):
        raise ValueError("invalid email")
    return email


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def recipient_key(email: str) -> str:
    return "email#" + digest(email)


def suppression_key(key: str) -> str:
    return "suppression#" + key.removeprefix("email#")


def year_withdrawal(now: int) -> int:
    date = datetime.fromtimestamp(now, timezone.utc)
    try:
        return int(date.replace(year=date.year + 1).timestamp())
    except ValueError:  # February 29 reaches twelve months on February 28.
        return int(date.replace(year=date.year + 1, day=28).timestamp())


@dataclass(frozen=True)
class Config:
    table_name: str
    configuration_set: str
    sender: str = "support@dynamicprogrammingsolutions.com"
    site_url: str = "https://crystallattice.dev"
    daily_send_limit: int = 100
    launch_withdraw_at: int = 0
    allowed_origins: tuple[str, ...] = ("https://crystallattice.dev",)

    @classmethod
    def from_env(cls) -> Config:
        site = validate_site_url(os.environ.get("SITE_URL", "https://crystallattice.dev"))
        origins = tuple(
            validate_preview_origin(origin)
            for origin in os.environ.get("ALLOWED_ORIGINS", site).split(",") if origin
        )
        if site not in origins:
            raise ValueError("The receipt origin must be in the approved origins.")
        return cls(
            table_name=os.environ["TABLE_NAME"],
            configuration_set=os.environ["CONFIGURATION_SET"],
            sender=os.environ.get("SENDER", "support@dynamicprogrammingsolutions.com"),
            site_url=site,
            daily_send_limit=int(os.environ.get("DAILY_SEND_LIMIT", "100")),
            launch_withdraw_at=int(os.environ.get("LAUNCH_WITHDRAW_AT", "0")),
            allowed_origins=origins,
        )

    def within_window(self, record: dict[str, Any], now: int) -> bool:
        return (
            int(record["withdrawAt"]) > now
            and (not self.launch_withdraw_at or now < self.launch_withdraw_at)
        )


class AwsStore:
    """Production DynamoDB adapter; transactions also publish token lookup."""

    def __init__(self, table_name: str, client: Any = None):
        import boto3
        from boto3.dynamodb.types import TypeDeserializer, TypeSerializer

        self.client = client or boto3.client("dynamodb")
        self.table = table_name
        self.serializer = TypeSerializer()
        self.deserializer = TypeDeserializer()

    def encode(self, value: dict[str, Any]) -> dict[str, Any]:
        return {key: self.serializer.serialize(item) for key, item in value.items()}

    def decode(self, value: dict[str, Any]) -> dict[str, Any]:
        return {key: self.deserializer.deserialize(item) for key, item in value.items()}

    @staticmethod
    def conditional(error: Exception) -> bool:
        response = getattr(error, "response", {})
        code = response.get("Error", {}).get("Code")
        return code == "ConditionalCheckFailedException" or (
            code == "TransactionCanceledException"
            and any(reason.get("Code") == "ConditionalCheckFailed"
                    for reason in response.get("CancellationReasons", []))
        )

    def get(self, key: str) -> dict[str, Any] | None:
        try:
            result = self.client.get_item(
                TableName=self.table, Key=self.encode({"pk": key}), ConsistentRead=True
            )
            return self.decode(result["Item"]) if "Item" in result else None
        except (BotoCoreError, ClientError):
            raise Unavailable("storage unavailable") from None

    def create(self, record: dict[str, Any]) -> bool:
        try:
            self.client.put_item(
                TableName=self.table, Item=self.encode(record),
                ConditionExpression="attribute_not_exists(pk)",
            )
            return True
        except (BotoCoreError, ClientError) as error:
            if self.conditional(error):
                return False
            raise Unavailable("storage unavailable") from None

    def reserve_budget(self, now: int, maximum: int) -> None:
        day = now // 86400
        try:
            self.client.update_item(
                TableName=self.table, Key=self.encode({"pk": f"budget#{day}"}),
                UpdateExpression="SET #kind = :kind ADD #count :one",
                ConditionExpression="attribute_not_exists(#count) OR #count < :maximum",
                ExpressionAttributeNames={"#count": "count", "#kind": "kind"},
                ExpressionAttributeValues=self.encode({
                    ":kind": "budget", ":one": 1, ":maximum": maximum,
                }),
            )
        except (BotoCoreError, ClientError) as error:
            if self.conditional(error):
                raise Capacity("daily capacity reached") from None
            raise Unavailable("storage unavailable") from None

    def claim(self, record: dict[str, Any], token_hash: str, now: int) -> bool:
        key = record["pk"]
        items = [
            {"Update": {
                "TableName": self.table, "Key": self.encode({"pk": key}),
                "UpdateExpression": (
                    "SET confirmationState = :sending, attemptAt = :now, "
                    "withdrawalTokenHash = :token, revision = revision + :one"
                ),
                "ConditionExpression": (
                    "revision = :revision AND withdrawAt > :now "
                    "AND (confirmationState = :ready OR "
                    "(confirmationState = :failed AND retryAfter <= :now))"
                ),
                "ExpressionAttributeValues": self.encode({
                    ":sending": "sending", ":now": now, ":token": token_hash,
                    ":one": 1, ":revision": record["revision"],
                    ":ready": "ready", ":failed": "failed",
                }),
            }},
            {"Put": {
                "TableName": self.table,
                "Item": self.encode({
                    "pk": "token#" + token_hash, "kind": "token",
                    "recipientKey": key,
                }),
                "ConditionExpression": "attribute_not_exists(pk)",
            }},
            {"ConditionCheck": {
                "TableName": self.table, "Key": self.encode({"pk": suppression_key(key)}),
                "ConditionExpression": "attribute_not_exists(pk)",
            }},
        ]
        old_token = record.get("withdrawalTokenHash")
        if old_token:
            items.append({"Delete": {
                "TableName": self.table, "Key": self.encode({"pk": "token#" + old_token})
            }})
        try:
            self.client.transact_write_items(TransactItems=items)
            return True
        except (BotoCoreError, ClientError) as error:
            if self.conditional(error):
                return False
            raise Unavailable("storage unavailable") from None

    def complete(self, key: str, token_hash: str, state: str, now: int) -> bool:
        values: dict[str, Any] = {
            ":state": state, ":now": now, ":token": token_hash,
            ":sending": "sending", ":one": 1,
        }
        expression = "SET confirmationState = :state, updatedAt = :now"
        if state == "sent":
            expression += ", confirmationSentAt = :now"
        elif state == "failed":
            expression += ", retryAfter = :retry"
            values[":retry"] = now + 86400
        expression += " ADD revision :one"
        try:
            self.client.transact_write_items(TransactItems=[
                {"Update": {
                    "TableName": self.table, "Key": self.encode({"pk": key}),
                    "UpdateExpression": expression,
                    "ConditionExpression": (
                        "confirmationState = :sending AND withdrawalTokenHash = :token"
                    ),
                    "ExpressionAttributeValues": self.encode(values),
                }},
                {"ConditionCheck": {
                    "TableName": self.table, "Key": self.encode({"pk": suppression_key(key)}),
                    "ConditionExpression": "attribute_not_exists(pk)",
                }},
            ])
            return True
        except (BotoCoreError, ClientError) as error:
            if self.conditional(error):
                return False
            raise Unavailable("storage unavailable") from None

    def suppress(self, record: dict[str, Any], status: str, now: int) -> bool:
        field = {
            "withdrawn": "withdrawnAt", "automatic": "automaticAt",
            "bounced": "bouncedAt", "complained": "complainedAt",
        }[status]
        try:
            self.client.transact_write_items(TransactItems=[
                {"ConditionCheck": {
                    "TableName": self.table, "Key": self.encode({"pk": record["pk"]}),
                    "ConditionExpression": "revision = :revision",
                    "ExpressionAttributeValues": self.encode({":revision": record["revision"]}),
                }},
                {"Update": {
                    "TableName": self.table,
                    "Key": self.encode({"pk": suppression_key(record["pk"])}),
                    "UpdateExpression": (
                        "SET #kind = :kind, recipientKey = :key, "
                        "createdAt = if_not_exists(createdAt, :now), #reason = :now ADD revision :one"
                    ),
                    "ConditionExpression": "attribute_not_exists(#reason)",
                    "ExpressionAttributeNames": {"#kind": "kind", "#reason": field},
                    "ExpressionAttributeValues": self.encode({
                        ":kind": "suppression", ":key": record["pk"], ":now": now, ":one": 1,
                    }),
                }},
            ])
            return True
        except (BotoCoreError, ClientError) as error:
            if self.conditional(error):
                return False
            raise Unavailable("storage unavailable") from None

    def records(self) -> Iterator[dict[str, Any]]:
        """Authenticated operator-only scan; the API role has no Scan permission."""
        cursor = None
        while True:
            args: dict[str, Any] = {"TableName": self.table, "ConsistentRead": True}
            if cursor:
                args["ExclusiveStartKey"] = cursor
            try:
                result = self.client.scan(**args)
            except (BotoCoreError, ClientError):
                raise Unavailable("storage unavailable") from None
            for item in result.get("Items", []):
                yield self.decode(item)
            cursor = result.get("LastEvaluatedKey")
            if not cursor:
                return

    def delete(self, record: dict[str, Any]) -> bool:
        delete: dict[str, Any] = {
            "TableName": self.table, "Key": self.encode({"pk": record["pk"]}),
            "ConditionExpression": "attribute_exists(pk)",
        }
        if record.get("kind") == "recipient":
            delete["ConditionExpression"] = "revision = :revision"
            delete["ExpressionAttributeValues"] = self.encode({":revision": record["revision"]})
        items = [{"Delete": delete}]
        if record.get("kind") == "recipient":
            marker = self.get(suppression_key(record["pk"]))
            removal: dict[str, Any] = {
                "TableName": self.table, "Key": self.encode({"pk": suppression_key(record["pk"])}),
                "ConditionExpression": "attribute_not_exists(pk)",
            }
            if marker:
                removal["ConditionExpression"] = "revision = :revision"
                removal["ExpressionAttributeValues"] = self.encode({":revision": marker["revision"]})
            items.append({"Delete": removal})
        if record.get("withdrawalTokenHash"):
            items.append({"Delete": {
                "TableName": self.table,
                "Key": self.encode({"pk": "token#" + record["withdrawalTokenHash"]}),
            }})
        try:
            self.client.transact_write_items(TransactItems=items)
            return True
        except (BotoCoreError, ClientError) as error:
            if self.conditional(error):
                return False
            raise Unavailable("storage unavailable") from None


def recipient_status(store: AwsStore, config: Config, record: dict[str, Any], now: int) -> str:
    marker = store.get(suppression_key(record["pk"]))
    if marker:
        if "complainedAt" in marker:
            return "complained"
        if "withdrawnAt" in marker or "automaticAt" in marker:
            return "withdrawn"
        return "bounced"
    return "active" if config.within_window(record, now) else "withdrawn"


class SesMailer:
    def __init__(self, config: Config, client: Any = None):
        import boto3
        from botocore.config import Config as ClientConfig

        self.config = config
        # SDK retries could resend after unknown acceptance: keep them disabled.
        self.client = client or boto3.client(
            "ses", region_name="us-west-2",
            config=ClientConfig(retries={"total_max_attempts": 1}, connect_timeout=3, read_timeout=5),
        )

    def send(self, email: str, token: str) -> None:
        text = (
            "You asked to be notified when the Crystal Lattice mobile apps become "
            "publicly available. Your address has been added to the mobile release waitlist.\n\n"
            "This is a receipt, not an email-verification step. No further action is needed.\n\n"
            f"Withdraw from the waitlist: {self.config.site_url}/waitlist/withdraw/#{token}\n\n"
            f"Privacy policy: {self.config.site_url}/privacy/\n\n"
            "If you did not request this, withdraw using the link above or contact "
            "support@dynamicprogrammingsolutions.com.\n\nDynamic Programming Solutions Kft.\n"
        )
        try:
            self.client.send_email(
                Source=f"Crystal Lattice <{self.config.sender}>",
                ReplyToAddresses=[self.config.sender],
                Destination={"ToAddresses": [email]},
                ConfigurationSetName=self.config.configuration_set,
                Message={
                    "Subject": {"Data": "You joined the Crystal Lattice mobile release waitlist",
                                "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": text, "Charset": "UTF-8"}},
                },
            )
        except (BotoCoreError, ClientError) as error:
            code = getattr(error, "response", {}).get("Error", {}).get("Code")
            if code in {"AccessDenied", "AccessDeniedException"}:
                # Never log the exception: it can include a sender, recipient or account ARN.
                logging.getLogger(__name__).error("SES receipt authorization denied")
                raise MailFailure(definitely_rejected=True) from None
            raise MailFailure(code in {
                "MessageRejected", "MailFromDomainNotVerifiedException",
                "ConfigurationSetDoesNotExistException", "InvalidParameterValue",
                "AccountSendingPausedException", "Throttling", "ThrottlingException",
            }) from None


class Application:
    def __init__(self, config: Config, store: AwsStore, mailer: Any, clock=time.time):
        self.config, self.store, self.mailer, self.clock = config, store, mailer, clock

    def signup(self, body: dict[str, Any]) -> tuple[int, str]:
        if set(body) != {"email", "consent", "consentVersion", "website"}:
            return 400, "invalid_request"
        if (
            body["consent"] is not True
            or body["consentVersion"] != CONSENT_VERSION
            or not isinstance(body["website"], str)
        ):
            return 400, "invalid_request"
        if body["website"]:
            return 202, "accepted"
        try:
            email = normalize_email(body["email"])
        except ValueError:
            return 400, "invalid_request"
        now = int(self.clock())
        if self.config.launch_withdraw_at and now >= self.config.launch_withdraw_at:
            return 202, "accepted"
        # A stable exhausted budget must not reveal whether an address is known.
        budget = self.store.get(f"budget#{now // 86400}")
        if budget and int(budget["count"]) >= self.config.daily_send_limit:
            raise Capacity("daily capacity reached")
        key = recipient_key(email)
        record = self.store.get(key)
        if record:
            if recipient_status(self.store, self.config, record, now) != "active":
                return 202, "accepted"
            state = record["confirmationState"]
            if state not in {"ready", "failed"} or (
                state == "failed" and int(record["retryAfter"]) > now
            ):
                return 202, "accepted"
        # Reserve before record creation; a throttled new request stores no recipient.
        self.store.reserve_budget(now, self.config.daily_send_limit)
        if record is None:
            self.store.create({
                "pk": key, "kind": "recipient", "emailHash": digest(email), "email": email,
                "consentVersion": CONSENT_VERSION,
                "createdAt": now, "updatedAt": now, "withdrawAt": year_withdrawal(now),
                "confirmationState": "ready", "revision": 0,
            })
            record = self.store.get(key)
        if record is None:
            raise Unavailable("storage unavailable")
        token = secrets.token_urlsafe(32)
        token_hash = digest(token)
        if not self.store.claim(record, token_hash, int(self.clock())):
            return 202, "accepted"
        # A withdrawal or delivery event can win before the actual send.
        current = self.store.get(key)
        if not current or recipient_status(self.store, self.config, current, int(self.clock())) != "active":
            return 202, "accepted"
        try:
            self.mailer.send(email, token)
        except MailFailure as error:
            self.store.complete(
                key, token_hash, "failed" if error.definitely_rejected else "ambiguous",
                int(self.clock()),
            )
            return 503, "service_unavailable"
        self.store.complete(key, token_hash, "sent", int(self.clock()))
        return 202, "accepted"

    def withdraw(self, body: dict[str, Any]) -> tuple[int, str]:
        if set(body) != {"token"} or not isinstance(body["token"], str):
            return 400, "invalid_request"
        token = body["token"]
        if not TOKEN_RE.fullmatch(token):
            return 400, "invalid_request"
        pointer = self.store.get("token#" + digest(token))
        now = int(self.clock())
        if pointer:
            # Bounded conditional retry if a send-completion event changed revision.
            for _ in range(3):
                record = self.store.get(pointer["recipientKey"])
                if not record or record.get("withdrawalTokenHash") != digest(token):
                    break
                marker = self.store.get(suppression_key(record["pk"]))
                if (marker and "withdrawnAt" in marker) or self.store.suppress(record, "withdrawn", now):
                    break
            else:
                raise Unavailable("storage unavailable")
        return 202, "withdrawn"

    def notification(self, message: dict[str, Any]) -> None:
        event = message.get("eventType", message.get("notificationType"))
        if event not in {"Bounce", "Complaint"}:
            return
        tag = message.get("mail", {}).get("tags", {}).get("ses:configuration-set", [])
        if tag != [self.config.configuration_set]:
            raise ValueError("unexpected configuration set")
        field = "bouncedRecipients" if event == "Bounce" else "complainedRecipients"
        section = message.get(event.lower(), {})
        for recipient in section.get(field, []):
            try:
                email = normalize_email(recipient.get("emailAddress"))
            except ValueError:
                continue
            for _ in range(3):
                record = self.store.get(recipient_key(email))
                if not record:
                    break
                status = "bounced" if event == "Bounce" else "complained"
                marker = self.store.get(suppression_key(record["pk"]))
                field = "bouncedAt" if event == "Bounce" else "complainedAt"
                if marker and field in marker:
                    break
                if self.store.suppress(record, status, int(self.clock())):
                    break
            else:
                raise Unavailable("storage unavailable")

    def automatic_withdrawals(self) -> None:
        now = int(self.clock())
        for snapshot in self.store.records():
            if snapshot.get("kind") != "recipient" or self.config.within_window(snapshot, now):
                continue
            for _ in range(3):
                record = self.store.get(snapshot["pk"])
                if not record or self.config.within_window(record, now):
                    break
                marker = self.store.get(suppression_key(record["pk"]))
                if marker or self.store.suppress(record, "automatic", now):
                    break
            else:
                raise Unavailable("storage unavailable")


def parse_body(event: dict[str, Any]) -> tuple[dict[str, Any] | None, int]:
    headers = {key.lower(): value for key, value in event.get("headers", {}).items()}
    if headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json":
        return None, 415
    body = event.get("body") or ""
    if not isinstance(body, str) or len(body.encode("utf-8")) > 4 * MAX_BODY_BYTES:
        return None, 413
    try:
        data = base64.b64decode(body, validate=True) if event.get("isBase64Encoded") else body.encode("utf-8")
        if len(data) > MAX_BODY_BYTES:
            return None, 413
        parsed = json.loads(data)
        return (parsed, 0) if isinstance(parsed, dict) else (None, 400)
    except (ValueError, UnicodeError):
        return None, 400


_application: Application | None = None


def application() -> Application:
    global _application
    if _application is None:
        config = Config.from_env()
        _application = Application(config, AwsStore(config.table_name), SesMailer(config))
    return _application


def handle_api(event: dict[str, Any], app: Application) -> dict[str, Any]:
    headers = {key.lower(): value for key, value in event.get("headers", {}).items()}
    origin = headers.get("origin")
    code = "invalid_request"
    status = 400
    if origin and origin not in app.config.allowed_origins:
        status, code = 403, "origin_denied"
    else:
        method = event.get("requestContext", {}).get("http", {}).get("method")
        path = event.get("rawPath")
        if method != "POST" or path not in {"/waitlist", "/waitlist/unsubscribe"}:
            status, code = 404, "not_found"
        else:
            body, status = parse_body(event)
            if body is not None:
                try:
                    status, code = app.signup(body) if path == "/waitlist" else app.withdraw(body)
                except Capacity:
                    status, code = 429, "capacity_reached"
                except Exception:  # noqa: BLE001 -- public privacy boundary
                    status, code = 503, "service_unavailable"
    response_headers = {"content-type": "application/json", "cache-control": "no-store"}
    if origin in app.config.allowed_origins:
        response_headers["access-control-allow-origin"] = origin
        response_headers["vary"] = "Origin"
    return {"statusCode": status, "headers": response_headers,
            "body": json.dumps({"status": code}, separators=(",", ":"))}


def api_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        return handle_api(event, application())
    except Exception:  # noqa: BLE001 -- public privacy boundary
        return {"statusCode": 503, "headers": {"content-type": "application/json", "cache-control": "no-store"},
                "body": '{"status":"service_unavailable"}'}


def suppression_handler(event: dict[str, Any], _context: Any) -> None:
    try:
        if event.get("source") == "aws.events":
            if (
                event.get("detail-type") != "Scheduled Event"
                or event.get("resources") != [os.environ["WITHDRAWAL_RULE_ARN"]]
            ):
                raise ValueError("unexpected schedule")
            application().automatic_withdrawals()
            return
        for record in event["Records"]:
            if record.get("EventSource") != "aws:sns":
                raise ValueError("unexpected event")
            if record["Sns"]["TopicArn"] != os.environ["SUPPRESSION_TOPIC_ARN"]:
                raise ValueError("unexpected topic")
            application().notification(json.loads(record["Sns"]["Message"]))
    except Exception:  # noqa: BLE001 -- prevent raw SNS/SDK data in retry logs
        # Raise a bounded error for Lambda retry/alarms, with no raw event/SDK cause.
        raise RuntimeError("suppression processing failed") from None