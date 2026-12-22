#!/bin/bash
# systemd must run as PID 1 so systemd-logind (linger) and the user manager
# (systemctl --user) behave as on a real machine.
set -e
exec /sbin/init
