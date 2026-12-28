# The Linux container the command-line tool is built in, for both
# architectures.
#
# `application/python/scripts/release_cli.py` builds this image when a
# release preset gives a Linux target to the `container` environment
# (`scripts/build_container.py`). By hand:
#
#     docker build --platform linux/arm64 -t crystal-lattice-cli-build:arm64 \
#         -f application/python/scripts/linux.Dockerfile application/python/scripts
#
# The command runs with the image's Python 3.11, the version every target is
# built with. The runtime an archive is built from is fetched by uv for the
# target (a standalone CPython), and the packages come from their wheels: so
# nothing of this image is in an archive, and the image needs only what the
# command and the Linux scenarios need to run. `curl`, `tar` and Bash are
# what the installer scenario runs.

FROM python:3.11-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN pip install uv \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# The commit's tree is copied here by the command.
WORKDIR /work/src
