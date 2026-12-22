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
# The same list of packages is what the Linux runner of the release workflow
# installs.

FROM ubuntu:22.04

ARG TARGETARCH
ARG RUST_TOOLCHAIN=1.93.1
ARG NODE_VERSION=20.19.5
ENV DEBIAN_FRONTEND=noninteractive

# WebKitGTK and its build dependencies are what Tauri needs to compile and
# run the application; `file` and `patchelf` are for the AppImage; `xz-utils`
# and `python3` for the steps below and for `build.py`; `xvfb`, `dbus` and
# `procps` for `scripts/package-checks/linux.sh`, which starts the built
# application under a virtual display.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential curl wget file xz-utils python3 ca-certificates \
        libwebkit2gtk-4.1-dev libssl-dev libayatana-appindicator3-dev \
        librsvg2-dev libxdo-dev patchelf libfuse2 xvfb dbus procps \
    && rm -rf /var/lib/apt/lists/*

# Node.js from its archive, for the version the other systems build with.
RUN set -eu; \
    arch=x64; if [ "$TARGETARCH" = "arm64" ]; then arch=arm64; fi; \
    curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${arch}.tar.xz" \
        | tar -xJ -C /opt; \
    ln -s "/opt/node-v${NODE_VERSION}-linux-${arch}" /opt/node
ENV PATH=/opt/node/bin:$PATH

# Rust, with the toolchain the other systems build with.
RUN curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain "${RUST_TOOLCHAIN}"
ENV PATH=/root/.cargo/bin:$PATH

WORKDIR /src/desktop/crystal-lattice-manage
