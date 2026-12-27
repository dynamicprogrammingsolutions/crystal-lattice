"""The build store in the download domain's stack and in the role the build
workflow assumes.

The templates are parsed as CloudFormation (the short forms such as
``!Sub`` are read, not resolved).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "deploy" / "aws-cli-downloads"


class Template(yaml.SafeLoader):
    """Reads ``!Tag`` short forms as the value they carry."""


def _carried(loader: yaml.SafeLoader, suffix: str, node: yaml.Node) -> Any:
    if isinstance(node, yaml.ScalarNode):
        return f"!{suffix} {loader.construct_scalar(node)}"
    if isinstance(node, yaml.SequenceNode):
        return [f"!{suffix}", *loader.construct_sequence(node)]
    return {f"!{suffix}": loader.construct_mapping(node)}


Template.add_multi_constructor("!", _carried)


def template(name: str) -> dict[str, Any]:
    return yaml.load((DEPLOY / name).read_text(encoding="utf-8"), Loader=Template)


def statement(policy: dict[str, Any], sid: str) -> dict[str, Any]:
    """A statement by its id, including one that is wrapped in a
    condition (``!If``)."""

    for found in policy["Statement"]:
        if isinstance(found, list):
            assert found[0] == "!If"
            found = found[2]
        if found.get("Sid") == sid:
            return found
    raise AssertionError(f"no statement {sid}")


def test_the_store_is_a_private_bucket_that_keeps_builds_thirty_days() -> None:
    stack = template("downloads.yaml")

    bucket = stack["Resources"]["BuildStoreBucket"]["Properties"]
    assert bucket["PublicAccessBlockConfiguration"] == {
        "BlockPublicAcls": True,
        "BlockPublicPolicy": True,
        "IgnorePublicAcls": True,
        "RestrictPublicBuckets": True,
    }
    assert bucket["BucketEncryption"]["ServerSideEncryptionConfiguration"] == [
        {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}
    ]
    # With no filter, the rule applies to every object.
    assert bucket["LifecycleConfiguration"]["Rules"] == [
        {
            "Id": "RemoveBuildsAfterThirtyDays",
            "Status": "Enabled",
            "ExpirationInDays": 30,
        }
    ]
    assert "builds-" in bucket["BucketName"]
    assert stack["Outputs"]["BuildStoreBucket"]["Value"] == "!Ref BuildStoreBucket"
    assert stack["Outputs"]["BuildStorePrefix"]["Value"] == "crystal-lattice-cli"
    # Nothing serves the store: the distribution's origins are the
    # downloads bucket only, and no bucket policy exists for it.
    distribution = stack["Resources"]["DownloadsDistribution"]["Properties"]
    origins = distribution["DistributionConfig"]["Origins"]
    assert origins and all("BuildStore" not in str(origin) for origin in origins)
    assert "BuildStoreBucketPolicy" not in stack["Resources"]


def test_the_role_reaches_the_store_only_when_one_is_named() -> None:
    role = template("github-oidc-role.yaml")

    parameters = role["Parameters"]
    assert parameters["BuildStoreBucket"]["Default"] == ""
    assert parameters["BuildStorePrefix"]["Default"] == "crystal-lattice-cli"
    assert parameters["ManageBuildStorePrefix"]["Default"] == "crystal-lattice-manage"
    assert parameters["ManageGitHubEnvironment"]["Default"] == "manage-release"
    assert role["Conditions"]["HasBuildStoreBucket"] == [
        "!Not",
        ["!Equals", "!Ref BuildStoreBucket", ""],
    ]

    policy = role["Resources"]["GitHubActionsDeployRole"]["Properties"]["Policies"][0][
        "PolicyDocument"
    ]
    write = statement(policy, "WriteBuildStoreObjects")
    assert write["Action"] == ["s3:GetObject", "s3:PutObject"]
    # One bucket, a prefix per product: the tool's and the application's.
    assert write["Resource"] == [
        "!Sub arn:aws:s3:::${BuildStoreBucket}/${BuildStorePrefix}/*",
        "!Sub arn:aws:s3:::${BuildStoreBucket}/${ManageBuildStorePrefix}/*",
    ]
    listing = statement(policy, "ListBuildStorePrefix")
    assert listing["Action"] == ["s3:ListBucket"]
    assert listing["Resource"] == "!Sub arn:aws:s3:::${BuildStoreBucket}"
    assert listing["Condition"]["StringLike"]["s3:prefix"] == [
        "!Ref BuildStorePrefix",
        "!Sub ${BuildStorePrefix}/*",
        "!Ref ManageBuildStorePrefix",
        "!Sub ${ManageBuildStorePrefix}/*",
    ]
    # A prefix of the download bucket is listed too: without the list, S3
    # answers "forbidden" to a HeadObject for a key that is not there, and
    # the publisher asking whether a version is published yet stops on it.
    downloads_listing = statement(policy, "ListDownloadsBucketPrefix")
    prefixes = downloads_listing["Condition"]["StringLike"]["s3:prefix"]
    assert "!Sub ${ManageDownloadsPrefix}/*" in prefixes
    assert "!Sub ${ManageDownloadsPrefix}" in prefixes
    # Both statements are conditional on a bucket being named, and vanish
    # (AWS::NoValue) when none is.
    statements = policy["Statement"]
    assert [value[:2] for value in statements if isinstance(value, list)] == [
        ["!If", "HasBuildStoreBucket"],
        ["!If", "HasBuildStoreBucket"],
    ]
    assert [value[2] for value in statements if isinstance(value, list)] == [
        write,
        listing,
    ]
    assert [value[-1] for value in statements if isinstance(value, list)] == [
        "!Ref AWS::NoValue"
    ] * 2
    # The role never deletes from the store; the bucket's lifecycle does.
    actions = {
        action
        for found in statements
        if isinstance(found, dict)
        for action in (
            found["Action"] if isinstance(found["Action"], list) else [found["Action"]]
        )
    }
    assert "s3:DeleteObject" not in actions
    assert "s3:GetObject" in statement(policy, "WriteDownloadsObjects")["Action"]


def test_the_scripts_carry_the_store_to_the_role_and_to_the_workflow() -> None:
    create = (DEPLOY / "create-github-oidc-role.sh").read_text(encoding="utf-8")
    configure = (DEPLOY / "configure-github-actions-vars.sh").read_text(
        encoding="utf-8"
    )
    common = (DEPLOY / "lib" / "common.sh").read_text(encoding="utf-8")

    assert 'build_store_bucket="$(stack_output BuildStoreBucket)"' in create
    assert 'BuildStoreBucket="$build_store_bucket"' in create
    assert 'build_store_bucket="$(read_output BUILD_STORE_BUCKET)"' in configure
    assert 'set_variable CLI_BUILD_STORE_BUCKET "$build_store_bucket"' in configure
    assert "does not expose BuildStoreBucket" in configure
    assert '"BUILD_STORE_BUCKET":"%s"' in common
    assert 'echo "BUILD_STORE_BUCKET=$build_store_bucket"' in common
