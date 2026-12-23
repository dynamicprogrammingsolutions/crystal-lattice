# AWS Build Lab

Build machines of Crystal Lattice Manage on EC2, for the targets that have no
machine of their own here: Windows x64 and Linux x64. Each machine is created
with its build tools installed, is reached through SSM with no port open to
the network, and terminates itself three hours after it started, so that
nothing keeps costing because a session was forgotten. macOS is not built
here: EC2 has no Mac for ARM, and a Mac needs a dedicated host.

It follows [the install lab](../aws-cli-install-lab): CloudFormation, the
`ALLOW_AWS_DEPLOY=1` switch for whatever creates or deletes, and the same
tags. The machines build with the same files every environment builds with
(`rust-toolchain.toml`, `.node-version`, `linux-packages.txt`), through the
same commands as on any other machine.

## What a machine is

| System | Image | Account that builds | Instance type (default) |
|---|---|---|---|
| `linux` | Ubuntu 22.04 for x64, or an image baked from it | `ubuntu` | `t3a.xlarge` (4 vCPU, 16 GB) |
| `windows` | Windows Server 2022, or an image baked from it | `Administrator` | `t3a.xlarge` |

Linux is Ubuntu 22.04 and not the install lab's Amazon Linux 2023: it is the
system of the Linux build image and the oldest the packages are meant to run
on, and the same package list serves. A machine builds its own architecture.

The default type is the smallest that was found to build comfortably; the
Windows machine in UTM built with 2 processors and 4 GB. At the default type
in Oregon an hour cost $0.15 (Linux) and $0.22 (Windows) when this was
written; `up.sh` reads the current price before it creates anything. A run
takes about an hour per system.

## Prerequisites

- The AWS CLI, configured for the account to use (the `default` profile
  unless `--profile` or `AWS_PROFILE` says otherwise).
- The session-manager plugin of the AWS CLI, on the PATH: the forwards go
  through it. On a Mac without an administrator session, the plugin's
  package can be expanded with `pkgutil --expand-full` and its binary put
  under `~/.local/bin`.
- `ALLOW_AWS_DEPLOY=1` for `up.sh`, `down.sh`, and `bake.sh`.
- Permission to create EC2 instances, security groups, IAM roles and
  instance profiles, CloudFormation stacks, SSM parameters and commands, and
  (for `bake.sh`) images; and access to the Price List API.
- The public key the machines accept: `~/.ssh/id_ed25519.pub` unless
  `--ssh-public-key` is given.

## Local settings

Region and instance type are settings of this machine, as options or as
environment variables; an option wins.

| Setting | Option | Environment variable | Default |
|---|---|---|---|
| Region | `--region` | `CRYSTAL_LATTICE_BUILD_LAB_REGION` | `us-west-2` (Oregon) |
| Instance type of Linux | `--instance-type` | `CRYSTAL_LATTICE_BUILD_LAB_LINUX_INSTANCE_TYPE` | `t3a.xlarge` |
| Instance type of Windows | `--instance-type` | `CRYSTAL_LATTICE_BUILD_LAB_WINDOWS_INSTANCE_TYPE` | `t3a.xlarge` |
| The public key | `--ssh-public-key` | `CRYSTAL_LATTICE_BUILD_LAB_SSH_PUBLIC_KEY` | `~/.ssh/id_ed25519.pub` |
| Where host keys are kept | | `CRYSTAL_LATTICE_BUILD_LAB_STATE_DIR` | `.state/` of this directory |

## Up

Create a machine with its tools installed and read its host key:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/up.sh --system linux
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/up.sh --system windows
```

It says what an hour costs first. The tools come from the package's own
setup scripts (`scripts/setup-linux-build-machine.sh`,
`scripts/setup-windows-build-vm.ps1`) with the files they read; Windows
takes about twenty minutes the first time, because of the C++ tools. From an
image `bake.sh` made, a machine is ready in a few minutes; `--fresh`
installs again from the public image.

When the first installation fails, the machine stays (until it terminates
itself) and the step can be run again on it:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/bootstrap.sh --system linux
```

## Run a command with the machine reached

`run.sh` opens a forward to the machine's SSH port, tells the command the
address, the port, the account, and the host key (in the variables that
`build.py` and `package-check.py` read), runs the command, and closes the
forward:

```bash
deploy/aws-build-lab/run.sh --system linux -- \
  python3 desktop/crystal-lattice-manage/scripts/build.py build \
  --target linux-amd64 --form app
```

Each system's complete verification:

```bash
target=linux-amd64; system=linux; version=$(python3 -c 'import json; print(json.load(open("desktop/crystal-lattice-manage/package.json"))["version"])')
for form in app app-with-cli; do
  deploy/aws-build-lab/run.sh --system $system -- \
    python3 desktop/crystal-lattice-manage/scripts/build.py build --target $target --form $form
done
for form in app app-with-cli; do
  deploy/aws-build-lab/run.sh --system $system -- \
    python3 desktop/crystal-lattice-manage/scripts/package-check.py $system \
    --directory desktop/crystal-lattice-manage/build/release/$version/$target/$form
done
```

For Windows the forms are `app app-with-cli cli`, and the package check of
`app-with-cli` takes the tool's installer too: add
`--cli-directory desktop/crystal-lattice-manage/build/release/<tool version>/windows-amd64/cli`.
The Windows service lifecycle tests need one more thing: a signed-in
desktop. A workspace service is a task of its user, and Task Scheduler runs
it only while that user is signed in, so on a machine where nobody signs in
`service install` ends with "no process is running". The application and the
packages need no desktop. Give the machine one (it restarts):

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/console.sh --system windows
deploy/aws-build-lab/run.sh --system windows -- \
  python3 application/python/scripts/service_vm_test.py run --python "C:\Program Files\Python312\python.exe"
```

The Linux service lifecycle tests run on the Linux machine natively, with
systemd, as root (the account must be able to enable lingering):

```bash
deploy/aws-build-lab/run.sh --system linux --user root -- \
  python3 application/python/scripts/service_machine_test.py run
```

A shell by hand, in a terminal that stays open:

```bash
deploy/aws-build-lab/forward.sh --system linux
```

It prints the `ssh` command for the forward, with the machine's key.

## A signed-in desktop for the Windows machine

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/console.sh --system windows
```

Automatic sign-in at boot for Administrator, then a restart: the password is
made on this machine, goes to the machine through SSM, and is kept nowhere.
`bake.sh` switches the sign-in off and removes its password before it keeps
an image, and makes a Windows image only after a restart, so that the change
is on disk and no session is open when the disk is read; a machine made from
an image needs `console.sh` again when the service tests are to run. It is needed for the Windows service lifecycle
tests only (Task Scheduler runs a user's tasks only while the user is signed
in).

## Status

```bash
deploy/aws-build-lab/status.sh            # both systems
deploy/aws-build-lab/status.sh --system linux
```

For each machine that exists: the instance, its state, its type, the hours
since it started, and what an hour costs.

## Keep an image

After a machine has its tools, keep it as an image, so that the next `up.sh`
starts from it:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/bake.sh --system linux
```

The image's id is noted in the SSM parameter
`/crystal-lattice/build-lab/<system>/ami`; only the newest image of a system
is kept. An image costs the storage of its disk while it exists, about a
hundred gigabytes.

## Down

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/down.sh --system linux
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/down.sh --all
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/down.sh --all --with-images
```

A machine also terminates itself three hours after it started. Images stay
until `--with-images`.

## How it is reached

The machine's security group has no inbound rule. `run.sh` and `forward.sh`
open an SSM port forwarding session from a local port to the machine's SSH
port, and SSH runs in batch mode with the host key that `up.sh` read through
SSM. Nothing of the machine is open to the network, and nothing of the
account is written anywhere: the CLI's own configuration is used.

The Windows machine gets the OpenSSH server and the key of an administrator
at its first boot; its tools go to folders every account can reach, named by
three machine-wide variables (`CRYSTAL_LATTICE_BUILD_TOOLS`, `CARGO_HOME`,
`RUSTUP_HOME`), because its system account installs them and another account
builds.

## What can go wrong

- **The price is not shown.** The Price List API answered nothing; the
  machine is still created. The prices above are what the default type cost
  when this was written.
- **A build is slower than at home.** The first build on a new machine
  compiles every dependency; an image made by `bake.sh` keeps nothing of a
  build, only the tools.
- **The Windows machine stops answering.** It terminates itself three hours
  after it started, whatever it was doing; `up.sh` again makes a new one.
- **`service install` says "no process is running" on the Windows
  machine.** Nobody is signed in at its console; `console.sh` gives it a
  desktop.
- **An image takes long.** One of a disk of a hundred gigabytes took about
  fifteen minutes; `bake.sh` waits for up to forty, and `bake.sh --ami`
  notes an image that was made already.

## Validation

Without an AWS account:

```bash
deploy/aws-build-lab/tests/offline.sh
```

It checks the syntax of every script, and what each command would ask AWS
for, with a stand-in for the CLI. With the account, the templates:

```bash
aws --region us-west-2 cloudformation validate-template \
  --template-body file://deploy/aws-build-lab/linux.yaml
aws --region us-west-2 cloudformation validate-template \
  --template-body file://deploy/aws-build-lab/windows.yaml
```
