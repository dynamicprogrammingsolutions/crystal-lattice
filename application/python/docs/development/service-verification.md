# Service verification routes

The `crystal-lattice service` backends (macOS launchd, Linux systemd, Windows
Task Scheduler) share one lifecycle test body
(`application/python/tests/service_harness.py`): install → health → status →
forced crash → restart by the service manager → stop → start → uninstall.
Each backend runs that body against its real service manager in three ways:

| Backend | Native test | From another OS |
|---|---|---|
| macOS launchd | `test_service_macos_integration.py` | — (needs a Mac) |
| Linux systemd | `test_service_linux_integration.py` | `test_service_linux_docker.py` (Docker, any host) |
| Windows Task Scheduler | `test_service_windows_integration.py` | `scripts/service_vm_test.py` (Windows VM over SSH) |

All lifecycle tests are marked `integration` and `service` (plus `docker`
for the Docker route), so they never run in the default package run. Start-at-login
and start-at-logon on real hardware remain human verification; the Docker
route proves Linux boot start through a container restart.

## Native

Run the backend's test file on that OS with the markers enabled:

```bash
pytest application/python/tests/test_service_macos_integration.py -m 'integration and service' -q
pytest application/python/tests/test_service_linux_integration.py -m 'integration and service' -q
pytest application/python/tests/test_service_windows_integration.py -m 'integration and service' -q
```

Each test skips with a reason when the platform's service manager is not
reachable (for example no `XDG_RUNTIME_DIR` for a systemd user session). The
tests register real units with unique `cl-svc-test-<id>` names and remove
them in teardown.

## Linux from macOS or Windows: Docker

`test_service_linux_docker.py` builds the fixture image in
`tests/fixtures/service-docker/` (Ubuntu 24.04 with systemd as PID 1,
`libpam-systemd` for the user manager, `polkitd` so a user can enable their
own lingering), installs the CLI from the mounted working tree into a venv
volume, and runs the native Linux test inside as an unprivileged user. It
then restarts the container to stand in for a boot and checks that the
service is running without anyone starting it.

```bash
pytest application/python/tests/test_service_linux_docker.py -m 'integration and docker and service' -q
```

Costs and state: the first run pulls `ubuntu:24.04` and installs packages
(a few minutes); the image and the `crystal-lattice-service-test-venv`
volume are reused by later runs. The container runs `--privileged` because
systemd needs a private `/run` and writable cgroups; it is throwaway and
removed after the test. Remove the cached state with
`docker volume rm crystal-lattice-service-test-venv` and
`docker rmi crystal-lattice-service-test:local`.

Why the fixture needs what it needs:

- `libpam-systemd`: without it `user@<uid>.service` fails with
  "`$XDG_RUNTIME_DIR` is not set" and `systemctl --user` cannot connect.
- `polkitd`: `loginctl enable-linger` for your own user is authorized
  through polkit; without the daemon logind answers "Access denied" and the
  service could not start at boot.

## Windows from macOS or Linux: a Windows VM

One-time setup (manual):

1. Install UTM (`brew install --cask utm`) and create a Windows 11 ARM VM
   from the evaluation ISO.
2. In the VM: Settings → System → Optional Features → add OpenSSH Server;
   start the service and set it to start automatically
   (`Start-Service sshd; Set-Service sshd -StartupType Automatic`).
3. Allow key login for your user: put your public key in
   `C:\Users\<user>\.ssh\authorized_keys` (for administrators in
   `C:\ProgramData\ssh\administrators_authorized_keys`, depending on the
   `sshd_config` default), and open TCP 22 in the VM.
4. Install Python for Windows (python.org) if the venv should be built from
   the source tree, or rely on `--python` pointing at a bundled runtime.

Then, from the repository root:

```bash
python application/python/scripts/service_vm_test.py vm-up --vm "Windows 11"   # prints the IP
python application/python/scripts/service_vm_test.py run --host <ip> --user <user>
python application/python/scripts/service_vm_test.py vm-down --vm "Windows 11"
```

`run` waits for SSH, streams the working tree (uncommitted changes included)
as a tar archive into `C:\crystal-lattice-src`, creates
`C:\crystal-lattice-venv` with the CLI installed from that tree, and runs the
native Windows test remotely; the exit code is the remote pytest exit code.
Use `--skip-install` to reuse the venv between runs.

Start-at-logon is human verification in the VM: reboot (or sign out and in),
then `crystal-lattice service status --name <name>` must report `running`
without anyone starting it.

## Unit tests

`test_service_launchd_backend.py`, `test_service_systemd_backend.py`, and
`test_service_task_scheduler_backend.py` run on any platform with the
service-manager commands replaced by a recording runner. They prove the unit
content (plist, unit file, task XML) and the exact commands; they are not
evidence that the real service manager accepts the unit.
