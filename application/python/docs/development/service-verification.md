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

One-time setup:

1. Create the VM in UTM: *Create a New Virtual Machine* → *Virtualize* →
   *Windows* → *Install Windows 10 or higher* with a Windows 11 ARM ISO
   (Microsoft's evaluation ISO; UTM links it from the wizard), shared
   networking (the default), at least 4 GB of memory and 40 GB of disk.
   Complete the Windows installation and sign in. `utmctl` (inside
   `/Applications/UTM.app`, not on PATH when UTM was downloaded from
   getutm.app) cannot create VMs, so this step is manual.
2. In the VM, run `tests/fixtures/service-vm/setup-windows-vm.ps1` in an
   elevated PowerShell. It enables the OpenSSH server with key login for the
   current user (the script embeds the maintainer's `~/.ssh/id_ed25519.pub`;
   paste your own key if another machine drives the harness), opens the
   firewall for SSH, and installs Python 3.12 through `winget`. The script
   prints the VM's IP address at the end.

Then, from the repository root:

```bash
python application/python/scripts/service_vm_test.py vm-up --vm "Windows"   # prints the IP
python application/python/scripts/service_vm_test.py run --host <ip> --user "<Windows user>"
python application/python/scripts/service_vm_test.py vm-down --vm "Windows"
```

`run` waits for SSH, streams the working tree (uncommitted changes included)
as a tar archive into `%USERPROFILE%\crystal-lattice-src`, creates
`%USERPROFILE%\crystal-lattice-venv` with the CLI installed from that tree,
and runs the native Windows test remotely; the exit code is the remote pytest
exit code. Use `--skip-install` to reuse the venv between runs. The Windows
user is the account name shown by `whoami` inside the VM; it may contain
spaces, so quote it.

Start-at-logon is human verification in the VM: reboot (or sign out and in),
then `crystal-lattice service status --name <name>` must report `running`
without anyone starting it.

Troubleshooting in the VM, from the host:

- `utmctl exec "Windows" --cmd <program> <args…>` runs a program in the
  guest as `SYSTEM` through the guest agent, for example to read the
  firewall or a log without SSH.
- Task Scheduler history is off by default. Enable it once with
  `utmctl exec "Windows" --cmd C:\Windows\System32\wevtutil.exe sl
  Microsoft-Windows-TaskScheduler/Operational /e:true`, then read
  `wevtutil qe Microsoft-Windows-TaskScheduler/Operational /c:60 /rd:true
  /f:text`: event 200 is the action launch, 201 its completion, 330 a stop
  by `schtasks /end`.
- A server that did not start leaves the reason in the service's
  `service.log`, or in `launcher.log` when the supervisor failed before that
  file existed.

## Unit tests

`test_service_launchd_backend.py`, `test_service_systemd_backend.py`, and
`test_service_task_scheduler_backend.py` run on any platform with the
service-manager commands replaced by a recording runner. They prove the unit
content (plist, unit file, task XML) and the exact commands; they are not
evidence that the real service manager accepts the unit.
