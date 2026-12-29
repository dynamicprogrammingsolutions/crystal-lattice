"""A Linux container on the machine a build is driven from.

One way to reach a container for everything that builds in one: the
management application's build (`desktop/crystal-lattice-manage/scripts/
build.py`) and the tool's release command (`application/python/scripts/
release_cli.py`) both call these functions.

A product brings a Dockerfile next to its build command. The image is built
from it when it is missing or older than the files it reads, and is named
``<image>:<arch>`` for one architecture (``linux/<arch>`` is the platform
Docker runs it as). A label on the image holds a digest of those files, so
that an edit to the Dockerfile builds the image again and nothing else does.

What runs inside the container is the product's own build command, with the
commit's tree copied there: nothing of the image is expected to end up in a
built archive. The image needs only what the command needs to run.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import shutil
import subprocess
from typing import Callable, Sequence

#: The label that holds the digest of what an image was built from.
IMAGE_LABEL = "io.crystallattice.dockerfile"


class ContainerError(RuntimeError):
    """A container that cannot be used; the message is the whole complaint."""


def docker_command() -> list[str]:
    """``docker``, when it is installed and its daemon answers."""

    if shutil.which("docker") is None:
        raise ContainerError(
            "Docker is not installed here: the container environment needs "
            "Docker Desktop or an equivalent"
        )
    try:
        answered = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired as error:
        raise ContainerError("Docker did not answer in time") from error
    if answered.returncode != 0:
        lines = [line for line in answered.stderr.splitlines() if line.strip()]
        reason = lines[-1].strip() if lines else f"exit code {answered.returncode}"
        raise ContainerError(f"Docker is not running ({reason})")
    return ["docker"]


def source_digest(*files: Path) -> str:
    """What an image is built from: the files its Dockerfile reads."""

    digest = hashlib.sha256()
    for file in files:
        digest.update(file.read_bytes())
    return digest.hexdigest()[:16]


def image_label(tag: str, *, docker: Sequence[str] = ("docker",)) -> str | None:
    """The digest an existing image says it was built from, or None when
    there is no such image."""

    inspect = subprocess.run(
        [
            *docker,
            "image",
            "inspect",
            tag,
            "--format",
            '{{index .Config.Labels "' + IMAGE_LABEL + '"}}',
        ],
        capture_output=True,
        text=True,
    )
    if inspect.returncode != 0:
        return None
    return inspect.stdout.strip() or None


def image_built_from(
    tag: str, digest: str, *, docker: Sequence[str] = ("docker",)
) -> bool:
    """Whether the image exists and was built from ``digest``."""

    return image_label(tag, docker=docker) == digest


def _streaming(argv: Sequence[str]) -> None:
    """Run a build of the image where its output can be seen; a failure is
    the exception ``subprocess`` raises."""

    subprocess.run(list(argv), check=True)


def ensure_image(
    tag: str,
    *,
    dockerfile: Path,
    context: Path,
    platform: str,
    sources: Sequence[Path],
    docker: Sequence[str] = ("docker",),
    rebuild: bool = False,
    run: Callable[[Sequence[str]], None] = _streaming,
    log: Callable[[str], None] = print,
) -> str:
    """The image ``tag``, built from ``dockerfile`` when it is missing or
    older than ``sources`` (the Dockerfile and what it reads). ``run``
    performs the build; a caller may pass one that reports the output its
    own way."""

    digest = source_digest(*sources)
    if rebuild or not image_built_from(tag, digest, docker=docker):
        log(f"== building the image {tag}")
        run(
            [
                *docker,
                "build",
                "--platform",
                platform,
                "-t",
                tag,
                "--label",
                f"{IMAGE_LABEL}={digest}",
                "-f",
                str(dockerfile),
                str(context),
            ]
        )
    return tag
