# Linux service verification image: Ubuntu with systemd as PID 1.
#
# Used by application/python/tests/test_service_linux_docker.py to run the
# systemd user-unit lifecycle (and a simulated boot via `docker restart`) on
# any host with Docker, including macOS. Not a distribution artifact.
FROM ubuntu:24.04

ENV container=docker
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        systemd systemd-sysv dbus libpam-systemd polkitd \
        python3 python3-venv ca-certificates procps \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash tester \
    # Units that have no meaning in a container.
    && rm -f /lib/systemd/system/multi-user.target.wants/* \
             /etc/systemd/system/*.wants/* \
             /lib/systemd/system/local-fs.target.wants/* \
             /lib/systemd/system/sockets.target.wants/*udev* \
             /lib/systemd/system/sockets.target.wants/*initctl* \
             /lib/systemd/system/basic.target.wants/* \
             /lib/systemd/system/plymouth* \
             /lib/systemd/system/systemd-update-utmp* \
    && systemctl set-default multi-user.target \
    # logind is D-Bus activated in this minimal image, which delays the start
    # of lingering users until something touches the bus; start it at boot
    # like a real system does.
    && mkdir -p /etc/systemd/system/multi-user.target.wants \
    && ln -s /lib/systemd/system/dbus.service /etc/systemd/system/multi-user.target.wants/dbus.service \
    && ln -s /lib/systemd/system/systemd-logind.service /etc/systemd/system/multi-user.target.wants/systemd-logind.service

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
