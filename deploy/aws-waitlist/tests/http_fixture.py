"""Local HTTP + production Lambda/SDK adapter, with simulated AWS and private inbox."""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import boto3
from moto import mock_aws

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import waitlist


def serve(port: int, state: Path, origin: str, site_url: str) -> None:
    os.environ.update({
        "AWS_DEFAULT_REGION": "us-west-2", "TABLE_NAME": "local-waitlist",
        "CONFIGURATION_SET": "local-receipt", "ALLOWED_ORIGINS": f"{site_url},{origin}",
        "SITE_URL": site_url,
    })
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName="local-waitlist", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        )
        client = boto3.client("ses")
        client.verify_email_identity(EmailAddress="support@dynamicprogrammingsolutions.com")
        client.create_configuration_set(ConfigurationSet={"Name": "local-receipt"})
        receipts = []
        lock = threading.Lock()

        def capture(params, **_):
            email = params["Destination"]["ToAddresses"][0]
            text = params["Message"]["Body"]["Text"]["Data"]
            link = text.split("Withdraw from the waitlist: ", 1)[1].split("\n", 1)[0]
            token = link.split("#", 1)[1]
            receipts.append({"key": waitlist.recipient_key(email), "token": token, "url": link})

        client.meta.events.register("before-parameter-build.ses.SendEmail", capture)
        config = waitlist.Config.from_env()
        app = waitlist.Application(config, waitlist.AwsStore(config.table_name),
                                   waitlist.SesMailer(config, client))
        waitlist._application = app

        def save():
            rows = {row["pk"]: {
                "status": waitlist.recipient_status(app.store, app.config, row, int(app.clock())),
                "hasEmail": "email" in row,
                "confirmationState": row["confirmationState"],
                "hasSuppression": app.store.get(waitlist.suppression_key(row["pk"])) is not None,
            } for row in app.store.records() if row.get("kind") == "recipient"}
            temporary = state.with_suffix(".tmp")
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(descriptor, "w") as output:
                json.dump({"records": rows, "receipts": receipts}, output)
            temporary.replace(state)

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_OPTIONS(self):
                self.send_response(204)
                self.send_header("access-control-allow-origin", origin)
                self.send_header("access-control-allow-methods", "POST")
                self.send_header("access-control-allow-headers", "content-type")
                self.end_headers()

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("content-length", "0"))).decode()
                event = {
                    "rawPath": self.path,
                    "headers": dict(self.headers),
                    "requestContext": {"http": {"method": "POST"}},
                    "body": body,
                }
                with lock:
                    response = waitlist.api_handler(event, None)
                    save()
                self.send_response(response["statusCode"])
                for key, value in response["headers"].items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(response["body"].encode())

        save()
        ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--site-url", required=True)
    args = parser.parse_args()
    serve(args.port, args.state, args.origin, args.site_url)