import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import boto3
import pytest
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("waitlist", "operations", "build"):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)


@pytest.fixture(scope="session")
def dynamodb_local_client():
    """Real local storage for concurrency: Moto transactions are not thread-safe."""
    container = None
    endpoint = os.environ.get("WAITLIST_DYNAMODB_LOCAL_ENDPOINT")
    try:
        if not endpoint:
            host = os.environ.get("DOCKER_HOST") or subprocess.check_output(
                ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                text=True, timeout=10,
            ).strip()
            if not host.startswith("unix://"):
                pytest.fail("Concurrency tests require a local Docker socket, not a remote daemon.")
            container = subprocess.check_output([
                "docker", "run", "--detach", "--rm", "--publish", "127.0.0.1::8000",
                "amazon/dynamodb-local:3.3.2",
                "-jar", "DynamoDBLocal.jar", "-inMemory", "-sharedDb", "-disableTelemetry",
            ], text=True, timeout=120).strip()
            port = subprocess.check_output(
                ["docker", "port", container, "8000/tcp"], text=True, timeout=10
            ).strip().rsplit(":", 1)[1]
            endpoint = f"http://127.0.0.1:{int(port)}"
        url = urlsplit(endpoint)
        if (
            url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1"}
            or url.username or url.password or url.query or url.fragment or url.path not in {"", "/"}
        ):
            pytest.fail("Local storage endpoint must be an uncredentialed loopback HTTP origin.")
        client = boto3.client(
            "dynamodb", region_name="us-west-2", endpoint_url=endpoint,
            aws_access_key_id="localwaitlist", aws_secret_access_key="localwaitlist",
            config=Config(retries={"total_max_attempts": 1}, connect_timeout=1, read_timeout=3),
        )
        deadline = time.monotonic() + 45
        while True:
            try:
                client.list_tables()
                break
            except (BotoCoreError, ClientError):
                if time.monotonic() >= deadline:
                    pytest.fail("Local DynamoDB did not become ready.")
                time.sleep(0.1)
        yield client
    finally:
        if container:
            subprocess.run(
                ["docker", "rm", "--force", container], capture_output=True, timeout=15, check=True
            )


@pytest.fixture
def local_store(dynamodb_local_client):
    from waitlist import AwsStore

    table = "waitlist-concurrency-" + uuid4().hex
    dynamodb_local_client.create_table(
        TableName=table, BillingMode="PAY_PER_REQUEST",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
    )
    try:
        yield AwsStore(table, dynamodb_local_client)
    finally:
        dynamodb_local_client.delete_table(TableName=table)