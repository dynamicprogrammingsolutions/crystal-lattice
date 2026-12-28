#!/usr/bin/env python3
"""A stand-in for the docker CLI, for the tests of the container environment.

Used by tests through a ``bin/docker`` that runs this file. It answers the
calls the container way makes, and nothing else:

    docker info --format …
    docker image inspect TAG --format …
    docker build …
    docker create …
    docker cp - CONTAINER:PATH       (a stream into the container)
    docker cp CONTAINER:PATH -       (the result, read from $FAKE_DOCKER_RESULT)
    docker start --attach CONTAINER
    docker inspect --format … CONTAINER
    docker rm --force CONTAINER

Every call is appended to ``$FAKE_DOCKER_LOG`` as one JSON line. The image
exists and is current when ``$FAKE_DOCKER_IMAGE_LABEL`` holds the digest the
image is asked for. ``$FAKE_DOCKER_DAEMON`` set to ``down`` makes every call
fail the way it does when the daemon is not running. The build in the
container ends with ``$FAKE_DOCKER_EXIT`` (0 unless set). The names of the
members of every stream copied into the container are appended to
``$FAKE_DOCKER_RECEIVED``, one stream a line.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import sys
import tarfile

CONTAINER = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"


def log(argv: list[str]) -> None:
    where = os.environ.get("FAKE_DOCKER_LOG")
    if where:
        with open(where, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(argv) + "\n")


def received(stream: bytes) -> None:
    """The names of the members of a tar stream sent into the container."""

    names: list[str] = []
    with tarfile.open(fileobj=io.BytesIO(stream), mode="r:*") as tar:
        for member in tar:
            names.append(member.name)
    where = os.environ.get("FAKE_DOCKER_RECEIVED")
    if where:
        with open(where, "a", encoding="utf-8") as handle:
            handle.write(" ".join(names) + "\n")


def main(argv: list[str]) -> int:
    log(argv)
    if os.environ.get("FAKE_DOCKER_DAEMON") == "down":
        print(
            "Cannot connect to the Docker daemon at unix:///var/run/docker.sock. "
            "Is the docker daemon running?",
            file=sys.stderr,
        )
        return 1
    head, *rest = argv
    if head == "info":
        print("24.0.7")
        return 0
    if head == "image" and rest[0] == "inspect":
        label = os.environ.get("FAKE_DOCKER_IMAGE_LABEL", "")
        if not label:
            print(f"Error: No such image: {rest[1]}", file=sys.stderr)
            return 1
        print(label)
        return 0
    if head == "build":
        return 0
    if head == "create":
        print(CONTAINER)
        return 0
    if head == "cp":
        if rest[0] == "-":
            received(sys.stdin.buffer.read())
            return 0
        source = rest[0]
        assert source.startswith(CONTAINER + ":"), source
        where = os.environ.get("FAKE_DOCKER_RESULT", "")
        if not where:
            print(
                f"Error response from daemon: Could not find {source}", file=sys.stderr
            )
            return 1
        sys.stdout.buffer.write(Path(where).read_bytes())
        return 0
    if head == "start":
        return int(os.environ.get("FAKE_DOCKER_EXIT", "0"))
    if head == "inspect":
        print(os.environ.get("FAKE_DOCKER_EXIT", "0"))
        return 0
    if head == "rm":
        print(CONTAINER)
        return 0
    print(f"fake docker: unexpected call {argv}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
