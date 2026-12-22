# The Linux build of Crystal Lattice Manage, for both architectures.
#
# `scripts/build.py` builds this image when it builds a Linux target from a
# machine that is not Linux. By hand:
#
#     docker build --platform linux/arm64 -t crystal-lattice-manage-build:arm64 \
#         -f desktop/crystal-lattice-manage/scripts/linux.Dockerfile desktop/crystal-lattice-manage
#
# Ubuntu 22.04 has the oldest C library among the systems the packages are
# meant to run on, so the packages built here run on it and on newer ones.
# The packages, the toolchain, and Node.js come from the files every other
# environment reads too: `linux-packages.txt`, `src-tauri/rust-toolchain.toml`,
# and `.node-version`.

FROM ubuntu:22.04

ARG TARGETARCH
ENV DEBIAN_FRONTEND=noninteractive

COPY scripts/linux-packages.txt /tmp/linux-packages.txt
# The list has comments; each other line is one package name.
RUN apt-get update \
    && grep -v '^#' /tmp/linux-packages.txt | xargs apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Node.js from its archive, in the version pinned for every environment.
COPY .node-version /tmp/node-version
RUN set -eu; \
    arch=x64; if [ "$TARGETARCH" = "arm64" ]; then arch=arm64; fi; \
    version="$(cat /tmp/node-version)"; \
    curl -fsSL "https://nodejs.org/dist/v${version}/node-v${version}-linux-${arch}.tar.xz" \
        | tar -xJ -C /opt; \
    ln -sfn "/opt/node-v${version}-linux-${arch}" /opt/node
ENV PATH=/opt/node/bin:$PATH

# Rust, with the toolchain pinned for every environment.
COPY src-tauri/rust-toolchain.toml /tmp/rust-toolchain.toml
RUN toolchain="$(sed -n 's/^channel = "\(.*\)"/\1/p' /tmp/rust-toolchain.toml)" \
    && test -n "$toolchain" \
    && curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain "$toolchain"
ENV PATH=/root/.cargo/bin:$PATH

WORKDIR /src/desktop/crystal-lattice-manage
