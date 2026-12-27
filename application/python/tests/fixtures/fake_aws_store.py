#!/usr/bin/env python3
"""A stand-in for the AWS CLI that keeps buckets as directories.

Used by tests through a ``bin/aws`` that runs this file. It answers the
calls the build store makes, and nothing else:

    s3 cp SRC DST [--recursive] [--content-type T] [--metadata k=v ...]
    s3api list-objects-v2 --bucket B --prefix P
    cloudformation describe-stacks --stack-name S

A bucket ``B`` is the directory ``$FAKE_AWS_ROOT/B``; every call is appended
to ``$FAKE_AWS_LOG`` as one JSON line. The stack answers with the bucket
named by ``$FAKE_STACK_BUCKET``, or fails when that is empty.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys


def main(argv: list[str]) -> int:
    args = list(argv)
    log = os.environ.get("FAKE_AWS_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(argv) + "\n")
    root = Path(os.environ["FAKE_AWS_ROOT"])

    def take(flag: str) -> str | None:
        if flag in args:
            index = args.index(flag)
            value = args[index + 1]
            del args[index : index + 2]
            return value
        return None

    take("--output")
    take("--region")
    content_type = take("--content-type")
    take("--metadata")
    while "--metadata" in args:
        take("--metadata")
    recursive = "--recursive" in args
    while "--recursive" in args:
        args.remove("--recursive")
    if len(args) < 2:
        print("usage: aws <service> <command> ...", file=sys.stderr)
        return 252
    service, command = args[0], args[1]
    positional = [arg for arg in args[2:] if not arg.startswith("--")]

    def local(path: str) -> Path:
        if path.startswith("s3://"):
            return root / path[len("s3://") :]
        return Path(path)

    if service == "cloudformation" and command == "describe-stacks":
        bucket = os.environ.get("FAKE_STACK_BUCKET", "")
        if not bucket:
            print(
                f"Unable to fetch stack attributes for {take('--stack-name')}",
                file=sys.stderr,
            )
            return 254
        print(
            json.dumps(
                {
                    "Stacks": [
                        {
                            "Outputs": [
                                {
                                    "OutputKey": "DownloadsBucket",
                                    "OutputValue": "downloads-unrelated",
                                },
                                {
                                    "OutputKey": "BuildStoreBucket",
                                    "OutputValue": bucket,
                                },
                            ]
                        }
                    ]
                }
            )
        )
        return 0
    if service == "s3api" and command == "list-objects-v2":
        bucket = take("--bucket")
        prefix = take("--prefix") or ""
        folder = root / str(bucket)
        keys = sorted(
            path.relative_to(folder).as_posix()
            for path in folder.rglob("*")
            if path.is_file()
            and not any(part.startswith(".") for part in path.relative_to(folder).parts)
            and path.relative_to(folder).as_posix().startswith(prefix)
        )
        if not keys:
            # As version 1 of the CLI answers an empty prefix.
            print(json.dumps({"RequestCharged": None, "Prefix": prefix}))
            return 0
        print(json.dumps({"Contents": [{"Key": key} for key in keys]}))
        return 0
    if service == "s3" and command == "cp":
        if len(positional) != 2:
            print("usage: aws s3 cp SOURCE DESTINATION", file=sys.stderr)
            return 252
        source, destination = positional
        if destination == "-":
            path = local(source)
            if not path.is_file():
                return 254
            sys.stdout.write(path.read_text(encoding="utf-8"))
            return 0
        if source.startswith("s3://"):
            if not local(source).exists():
                # A folder that is not there: the real CLI copies nothing
                # and says nothing; a single file that is not there fails.
                return 0 if recursive else 254
            target = local(destination)
            if recursive:
                shutil.copytree(local(source), target, dirs_exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(local(source), target)
            return 0
        target = local(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(local(source), target)
        # What was uploaded with which content type, kept outside the bucket.
        meta = root / ".meta" / destination[len("s3://") :]
        meta.parent.mkdir(parents=True, exist_ok=True)
        meta.write_text(json.dumps({"content_type": content_type}), encoding="utf-8")
        return 0
    print(f"the fake AWS CLI does not know: {service} {command}", file=sys.stderr)
    return 252


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
