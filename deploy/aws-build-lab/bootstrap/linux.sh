#!/bin/bash
# What up.sh runs on a new Linux machine, as root, through SSM. The words
# in capitals between two at signs are filled in by up.sh.
#
#   1. the account that builds, with the key of the one that starts it;
#   2. the setup script of the package with the files it reads, run as that
#      account: Rust's registry then belongs to it, as on any machine.
set -euo pipefail

user=@@USER@@
key='@@PUBLIC_KEY@@'
tools="/home/$user/crystal-lattice-build-tools"

id "$user" >/dev/null 2>&1 || useradd -m -s /bin/bash "$user"
usermod -aG sudo "$user"
install -d -m 700 -o "$user" -g "$user" "/home/$user/.ssh"
printf '%s\n' "$key" > "/home/$user/.ssh/authorized_keys"
chown "$user:$user" "/home/$user/.ssh/authorized_keys"
chmod 600 "/home/$user/.ssh/authorized_keys"
systemctl enable --now ssh

# The same key for root: the service lifecycle tests run as root, because
# enabling lingering for oneself from an SSH session otherwise waits for an
# administrator to answer (polkit), and nothing can answer there.
install -d -m 700 /root/.ssh
printf '%s\n' "$key" > /root/.ssh/authorized_keys
chmod 600 /root/.ssh/authorized_keys

# Laid out as in the package: the setup script sits in scripts/ and reads
# the package list beside it and the other files one level up.
mkdir -p "$tools/scripts/src-tauri" "$tools/src-tauri"
printf '%s' '@@SETUP@@' | base64 -d > "$tools/scripts/setup-linux-build-machine.sh"
printf '%s' '@@PACKAGES@@' | base64 -d > "$tools/scripts/linux-packages.txt"
printf '%s' '@@NODE_VERSION@@' | base64 -d > "$tools/.node-version"
printf '%s' '@@RUST_TOOLCHAIN@@' | base64 -d > "$tools/src-tauri/rust-toolchain.toml"
chown -R "$user:$user" "$tools"

echo "== the build tools, as $user (the log is /home/$user/setup.log)"
if ! runuser -u "$user" -- sh "$tools/scripts/setup-linux-build-machine.sh" > "/home/$user/setup.log" 2>&1; then
  tail -n 40 "/home/$user/setup.log"
  exit 1
fi
tail -n 4 "/home/$user/setup.log"
