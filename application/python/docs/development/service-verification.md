# Service verification routes

The `crystal-lattice service` backends (macOS launchd, Linux systemd, Windows
Task Scheduler) share one lifecycle test body
(`application/python/tests/service_harness.py`): install → health → status →
forced crash → restart by the service manager → stop → start → uninstall.
Each backend runs that body against its real service manager in three ways:

| Backend | Native test | From another OS |
|---|---|---|
| macOS launchd | `test_service_macos_integration.py` | — (needs a Mac) |
| Linux systemd | `test_service_linux_integration.py` | `test_service_linux_docker.py` (Docker, any host); `scripts/service_machine_test.py` (a Linux machine over SSH) |
| Windows Task Scheduler | `test_service_windows_integration.py` | `scripts/service_vm_test.py` (a Windows machine over SSH: a VM in UTM, or a cloud machine) |

All lifecycle tests are marked `integration` and `service` (plus `docker`
for the Docker route), so they never run in the default package run.
Linux boot start is proven by the Docker route (a container restart),
and the Windows logon start was verified in the VM on 2026-12-16.
Start-at-login on macOS is a check for a person at the machine; it was
waived by the user on 2026-12-16 and can be repeated by hand (see Native).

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

Start-at-login on macOS is a check for a person at the machine:

```bash
crystal-lattice service install --here --name login-check --port 56789
# reboot, log in, then:
crystal-lattice service status --name login-check   # must report running
crystal-lattice service uninstall --name login-check
```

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

Start-at-logon was verified this way on 2026-12-16: a service installed
under the VM user's profile, the VM restarted, the user signed in, and
`crystal-lattice service status --name <name>` reported `running` without
anyone starting it. To repeat it: reboot the VM (or sign out and in) and
read the status.

The same harness serves any Windows machine reached over SSH, a cloud
machine included (`deploy/aws-build-lab`). A workspace service is a task of
its user, and Task Scheduler runs it only while that user is signed in: on a
machine where nobody signs in, `service install` ends with "no process is
running". A machine of the build lab is given a signed-in desktop first:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/console.sh --system windows
deploy/aws-build-lab/run.sh --system windows -- \
  python3 application/python/scripts/service_vm_test.py run --python "C:\Program Files\Python312\python.exe"
```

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

## A Linux machine over SSH

`application/python/scripts/service_machine_test.py` runs the same tests on
a Linux machine with systemd, where no container is involved:

```bash
python3 application/python/scripts/service_machine_test.py run --host <host> --user root
```

It syncs the tree, makes a venv on the machine, installs the tool there, and
runs the test file. `--skip-install` reuses the venv; `--port`, `--key`, and
`--known-hosts` reach a machine behind a forward.

The account must have a systemd user session and be able to enable
lingering: an SSH login of root has both. For a regular account,
`loginctl enable-linger` waits for an administrator to answer on a real
machine, so the tests do not run there; the Docker route keeps the regular
account's coverage. The boot case is the Docker route's and is skipped here.

The build lab (`deploy/aws-build-lab`) names its machine to the script:

```bash
deploy/aws-build-lab/run.sh --system linux --user root -- \
  python3 application/python/scripts/service_machine_test.py run
```

## Unit tests

`test_service_launchd_backend.py`, `test_service_systemd_backend.py`, and
`test_service_task_scheduler_backend.py` run on any platform with the
service-manager commands replaced by a recording runner. They prove the unit
content (plist, unit file, task XML) and the exact commands; they are not
evidence that the real service manager accepts the unit.
