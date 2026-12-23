# Distribution and first run: product behavior

## The forms

Crystal Lattice Manage is one application, one binary per system and
architecture, shipped in three forms that differ only in what the installer
carries:

| Form | Carries | On first run |
|---|---|---|
| Application only | The application | The application offers to set up the command-line tool, downloading the released archive |
| Command-line tool only | The released archive wrapped in an installer on Windows; on macOS and Linux the script installers as before | Nothing changes for users of the script installers |
| Application with the tool | The application plus the released archive as a resource | The application installs the tool from the bundled copy, without a download; starting at sign-in is offered switched on |

| System | Packages | Installed |
|---|---|---|
| macOS (Apple silicon and Intel in one bundle) | An application bundle and a disk image | Where the user puts it, by the image's `Applications` link |
| Windows x64 and ARM64 | An NSIS installer per architecture, per user, without questions | `%LOCALAPPDATA%\Crystal Lattice Manage\`, listed among the user's programs, with a Start menu entry |
| Linux x64 and ARM64 | A Debian package and an AppImage | `/usr/bin/crystal-lattice-manage`, with its resources under `/usr/lib/Crystal Lattice Manage/` |

A bundle for two architectures carries both released archives; the
application installs the one of the architecture it runs as.

## Where the command-line tool lives

The application installs the released archive, unchanged, under the root the
script installers use, in a directory named `v<version>-<target>` (the
archive's name without the package's prefix; short, because Windows limits a
path to 260 characters unless long paths are switched on), and adds a
`current` link:

| System | Root | `current` |
|---|---|---|
| Windows | `%USERPROFILE%\.local\opt\crystal-lattice-cli\` | a directory junction |
| macOS | `~/.local/opt/crystal-lattice-cli/` | a symbolic link |
| Linux | `~/.local/opt/crystal-lattice-cli/` | a symbolic link |

A workspace service records its interpreter through `current`. An upgrade
adds a version directory and moves the link: a running service is untouched
until it restarts, and a restart runs the new version. The script installers
are unchanged by this; on Windows they write the command
`crystal-lattice.cmd` into `%LOCALAPPDATA%\Programs\Crystal Lattice\bin`,
and the installer of the tool alone runs that same script on the archive it
carries.

## Upgrade and removal

- Upgrading the application over an older version keeps the user's settings.
- Removing the application keeps the user's settings and leaves installed
  workspace services running, and says so.
- Removing the command-line tool keeps a version that a workspace service
  still runs from, or that the application's `current` link points to, and
  says so; with nothing using it, the version and its command are removed.

## Signing

Windows installers and the application are signed with Azure Artifact
Signing; the macOS bundle and disk image are signed with the Developer ID
application identity and notarized. Unsigned candidates come first, so that
nothing else waits for the signing account. *(Target: no package has been
signed yet.)*

## The first run

**From the application.** A new user who has the application reaches a
running workspace without the terminal: the application finds the
command-line tool or sets it up (from the bundle, or by download), the user
chooses a folder and names the workspace, the application installs the
service and shows the phase while it starts, then how to connect from
another device, then the offer to start at sign-in. Implemented; verified by
the user at its checkpoints on macOS; acceptance on clean systems is
pending.

**From the command line.** A user who installs only the tool starts a
workspace with `crystal-lattice` and sees which step a long start is in.
*(Target: the terminal does not show the startup phase yet; the service
command does.)*

## Package channels and PyPI *(target)*

Scoop, Homebrew, winget, and the AUR carry the tool; `pipx install` and `uv
tool install` work after PyPI publication. A project that declares Crystal
Lattice as a dependency can import `agent_core` and `agent_app`. What PyPI
publication covers is an open question of the owning task.

## The visibility of a start

While a server prepares to serve, the service command reports the phase and
its progress, and waits up to an hour while the server is alive. Implemented
in `crystal-lattice service` and in the application. In the terminal's own
start, the same events are shown as one line per plugin. *(Target.)*
