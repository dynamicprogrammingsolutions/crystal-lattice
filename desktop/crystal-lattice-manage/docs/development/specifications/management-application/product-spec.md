# Management application: product behavior and target experience

Status: Target. Nothing is implemented; [requirements.md](requirements.md)
records the state of each outcome.

## Purpose

Crystal Lattice Manage gives a person who does not use a terminal the same
control over Crystal Lattice's server that the command line gives: a server
that starts at sign-in, restarts after a crash, can be stopped and restarted,
and says what state it is in. It also takes a new user from installation to a
running workspace without a command.

The application is deliberately small. It does one thing, through the
operating system's service manager, and leaves everything else to the
products that already do it.

## Who it is for

- **A new user** who has installed Crystal Lattice, or is installing it, and
  does not work in a terminal. This is the primary user.
- **An existing command-line user** who wants a visible switch and a status
  next to the command line.

## Target experience

Marion installs Crystal Lattice on her Windows laptop with the installer that
contains both the application and the command-line tool. She opens Crystal
Lattice Manage. It finds the command-line tool without her doing anything,
asks for a folder, and shows her new workspace go through "Preparing plugins"
to "Running on 127.0.0.1:9000". She quits the application. The next morning,
after signing in, the server is running and the application's icon in the
notification area says so. A week later one workspace shows "Needs attention:
the port is in use". She opens the log from the menu, sees which process holds
the port, and fixes it.

## Concepts

| Term | Meaning |
| --- | --- |
| Workspace | A folder whose server runs as a service. In the application, a workspace is one installed service: it has a name, a folder, and the options the service was installed with. |
| Service | What `crystal-lattice service` installs for a workspace: the operating system's unit that runs and restarts the server. |
| Command-line tool | The `crystal-lattice` command together with the runtime installed with it. |
| Address | The `http://<host>:<port>` address of a workspace's running server. It is what a client connects to. By itself it is not a page to open. |
| Service log | What the supervisor and the server print: the lifecycle of the service, and what the console would have shown. |
| Application log | The log the server writes in its workspace for diagnosis. |
| Startup phase | What a server is doing before it answers: preparing its plugins, or starting. |

## The tray

The application shows one icon in the Windows notification area, the macOS
menu bar, or the Linux system tray. The icon is the same in every state. Its
tooltip names the application and, when any workspace needs attention, how
many.

The icon's menu has three parts.

**One entry per workspace.** The entry is titled with the workspace's name
and its state, and contains the actions that apply in that state:

| Action | Shown when | Does |
| --- | --- | --- |
| Start | Stopped, Failed | `crystal-lattice service start` |
| Stop | Preparing plugins, Starting, Running, Not answering | `crystal-lattice service stop` |
| Restart | Preparing plugins, Starting, Running, Not answering, Stopped, Failed | `crystal-lattice service restart` |
| Open | Running, and the server offers the web application | Opens the web application's address in the default browser |
| Logs | Always for an installed service | Shows the service log in the window |
| Copy address | Running | Puts the address on the clipboard |
| Remove… | Always for an installed service | Asks for confirmation, then `crystal-lattice service uninstall` |

A workspace's address on its own is not something to open. The Open action
exists only for a running workspace whose server offers the web application
at an address; until then there is no Open action. How the application learns
that address is defined when the server serves the web application.

**Application actions.** Add workspace… opens the add-workspace dialog. Show
workspaces opens the window.

**Settings and exit.** Start at sign-in is a checkable entry. Settings…
opens the window on its settings. Quit closes the application and nothing
else: workspace servers keep running.

With no workspace the menu shows a disabled row, "No workspaces yet", above
**Add workspace…**. Without a usable command-line tool it shows a disabled
row, "Command-line tool not found", above **Set up…**.

The menu is rebuilt after every action. While any workspace is preparing
plugins or starting, the application refreshes every two seconds; otherwise
every thirty seconds.

Activating the icon shows the menu on macOS and opens the window on Windows
and Linux; the menu is a right-click or long press there.

## The workspaces window

One window, titled "Crystal Lattice Manage".

One line at the top shows which command-line tool is in use and its
version, with **Change…** to choose another. Without one, it says so and
offers **Set up…**.

Another line shows the bridge of this computer:

| Situation | The line says | Button |
| --- | --- | --- |
| No bridge address is configured | "Bridge: not set up" | **Set up a bridge…** |
| Configured, and this computer is signed in | "Bridge: `<host>`, signed in" | **Change bridge…** |
| Configured, and not signed in | "Bridge: `<host>`, not signed in" | **Sign in to the bridge…**, **Change bridge…** |
| The sign-in server is temporarily unavailable | "Bridge: `<host>`, sign-in server temporarily unavailable" | **Sign in to the bridge…**, **Change bridge…** |

The buttons are named for the bridge because the line about the tool has a
**Set up…** and a **Change…** of its own.

The list has one row per workspace with its name, folder, state, and address,
and these buttons: Connect…, Start or Stop, Restart, Logs, Remove…, and Open
when the workspace is running and the server offers the web application. The
address in the row is the one on this computer, for Crystal Lattice Control
Desktop. Above the list is **Add workspace…**.

With no workspace the list is replaced by one sentence: "No workspaces yet.
Add one to run its server as a service that starts when you sign in."

Selecting a row does not navigate away; the list stays visible.

## The log view

**Logs** opens the logs of one workspace in the window. Each shows the last
200 lines and follows the log while the view is open:

- the **service log**, what a person at a terminal would have seen;
- the **application log**, what diagnosis needs: information and detail that
  the console does not show. It is not offered for a workspace whose server
  writes none.

Buttons: **Open log file**, which opens the shown log with the default
application for `.log` files, **Restart**, and **Back**.

The view is also where a workspace's **log level** is chosen: the server's
default, or `DEBUG`, `INFO`, `WARNING`, or `ERROR`. The level is a property
of the service. It applies when the server starts again, which the view
says, and **Restart** is at hand. The words of the service command are shown
with the choice.

Adding a workspace and the first run also show the log while the server is
preparing or starting.

## Adding a workspace

The dialog asks for:

| Field | Default | Note |
| --- | --- | --- |
| Folder | Empty; required | Chosen with the system's folder picker |
| Name | The folder's name | The service's name is made from it and must be unique |
| Port | Empty | Empty means a free port is chosen and remembered |
| Other devices on this network can reach it | Off | Binds the server to all network interfaces |
| Advertise it on this network (experimental) | Off | Makes the server discoverable through Bonjour |
| Reachable from anywhere through the bridge | Off | Shown once this computer has a bridge address. Until then the dialog says that a bridge is needed and offers **Set up a bridge…**. The server registers with the configured bridge; there is no address in the dialog |
| Advanced: Name in automatic discovery | Empty | Empty means the workspace's own name |
| Advanced: Name at the bridge | Empty | Empty means the workspace's own name |

**Install and start** runs `crystal-lattice service install` for the folder
with the chosen options and follows the result in the dialog until the
workspace runs:

```text
Installing the service…
Preparing plugins: claude-tools (3 of 12)
Starting…
Running on 127.0.0.1:9000
```

Preparing plugins can take a very long time. While it does, **Stop** and
**Restart** are available in the dialog, and the log is one click away.

If the installation fails, the dialog shows the message from
`crystal-lattice`, with **Logs**, **Try again**, and **Remove**. Try again
removes what the failed attempt left and installs again with the same
choices.

Problems found before anything is installed are shown in the dialog: a folder
that already has a service, a name already in use, a port that is in use.

## Connecting from other devices

**Connect…** is the first button of every row and of every workspace's menu
in the tray. It opens "Connect to <workspace>", one block per way:

| Way | For | When it is available | When it is not |
| --- | --- | --- | --- |
| On this computer | Crystal Lattice Control Desktop | Always: `http://127.0.0.1:<port>` with **Copy address**; the text says a phone cannot use it | Never off |
| On this network, by address | A phone on the same network | The server listens on the network and an address was found: the address with **Copy address** | "This workspace listens on this computer only." and **Allow other devices…**; or, with the network on and no address, "The server listens on this network, but no address of this computer was found." |
| On this network, automatic discovery (experimental) | A phone on the same network | The server advertises itself: the name to choose in Crystal Lattice Control | "This workspace is not advertised." and **Advertise… (experimental)** |
| From anywhere, through a bridge | A phone anywhere | Connected: "Connected as "<name>"" and the steps in Crystal Lattice Control | In turn: **Set up a bridge…**, **Use the bridge**, or **Sign in…**, each with a sentence that says what is missing |

The address for this network is the one the command-line tool prints at
startup. `127.0.0.1` is never offered to a phone.

Each button that turns a way on restarts the workspace's server, so the
application asks first: "Restart <name>? <what changes>. The server restarts;
its sessions are kept." It then runs `crystal-lattice service reinstall`
with only that change. A workspace that is stopped stays stopped; the panel
says so and offers **Start**.

**Sign in…** signs in the computer when the computer is not signed in, and
the one workspace when the computer is signed in and only that workspace
still asks: a workspace with a configuration of its own keeps a sign-in of
its own.

**Instructions for Crystal Lattice Control** opens the phone application's
instructions in the default browser.

Under **Advanced** are the two names, "Name in automatic discovery" and
"Name at the bridge"; **Save names** runs `reinstall` with them, after the
same question.

### The bridge dialog

**Set up a bridge…** and **Change bridge…** open one dialog with the
address. The field is empty, or holds the current address. **Use default**
fills in the demonstration bridge's address, which the application asks of
the command-line tool; it holds no address of its own, and nothing is filled
in until the button is chosen.

**Save** runs `bridge check` on the typed address: when no bridge answers,
the dialog shows the tool's words and sets nothing. When one answers, the
dialog runs `config set application.bridge_url <address>` with the address as
the tool would use it, so that a bare host is stored as the WebSocket URL the
server reads. It then says that the address is saved and how the bridge signs
people in ("This bridge signs people in with an account"), offers **Sign in**
when the computer is not signed in, and offers **Restart the N workspaces
that use the bridge**, since running servers keep the previous address until
they restart.

**Remove** runs `config unset application.bridge_url`.

### The sign-in panel

**Sign in to the bridge…** starts `crystal-lattice auth login bridge
--no-open --json` and follows it: while it is pending, the panel shows the
link with **Open browser** and, when the bridge's provider needs one, the
code with **Copy code**, and **Cancel**. Leaving the panel or choosing
**Cancel** stops the command the way Ctrl-C does, so that it cancels the
attempt. The notice says "Signed in to the bridge." when it is done.

## Removing a workspace

**Remove…** asks: "Remove <name>? This stops the workspace's server and
removes its service. The folder and everything in it, including its `.crystal`
directory, stay as they are." Confirming runs `crystal-lattice service
uninstall`.

## The first run

The first run starts when the application has no settings yet.

1. **Welcome.** "Crystal Lattice Manage keeps a server running for each of
   your workspaces. It starts when you sign in and restarts after a crash."
   **Get started**.
2. **Command-line tool.** One of three cases. Found: "Found the Crystal
   Lattice command-line tool, version 0.2.5" and where; **Use this** or
   **Choose another…**. Not found, and the installer included it: "It was
   included with this installation; nothing is downloaded"; **Install**. Not
   found, and nothing is included: "About 110 MB is downloaded";
   **Install**, **Choose an existing installation…**, or **Not now**.
3. **First workspace.** "Choose a folder to run as your first workspace."
   **Choose folder** opens the add-workspace dialog; **Skip** is available.
4. **How to connect.** The same panel as **Connect…** for the first
   workspace, which is described under "Connecting from other devices". When
   the server offers the web application, the step also offers **Open
   Crystal Lattice**, which opens it in the default browser.
5. **Start at sign-in.** A check box; see the settings below.

Each step can be left and is reachable again from the window.

## Finding and setting up the command-line tool

The application looks for the command-line tool in this order and uses the
first one that answers `crystal-lattice version --json`:

1. the location saved in its settings;
2. the runtime the application installed itself;
3. `crystal-lattice` on `PATH`;
4. the default locations of the script installers: `~/.local/bin`,
   `~/bin`, `%LOCALAPPDATA%\Programs\Crystal Lattice\bin`, and the `current`
   link under the installers' root.

**Change…** opens a file picker. The chosen program is checked the same way
and saved; one that does not answer is refused with a message.

**Install** unpacks a released archive, unchanged, into the stable location
defined for the CLI, verifies that the installed command answers, and then
uses it. The archive is the one shipped inside the installer when there is
one, and otherwise the current release downloaded from the project's download
domain. The dialog shows which of the two is happening and reports a failed
download as such, without changing anything that was installed before.

The stable location is `~/.local/opt/crystal-lattice-cli`
(`%USERPROFILE%\.local\opt\crystal-lattice-cli` on Windows), where a
directory is named `v<version>-<target>`, the archive's name without the
package's prefix, and a link named `current` points at the version in use.
The short name is a requirement: Windows limits a path to 260 characters
unless long paths are switched on for the machine, and the tool's files lie
up to 169 characters deep inside the version directory. A new version is
unpacked into a staging folder beside the place, given the short name there,
and moved into its place before it is checked — the place is free, or holds
a remnant of the same version that does not answer; the link to the tool in
use moves only after the check. The check runs from where the tool will live,
because the limit applies to that place and a staging place is 30 characters
deeper: under a default Windows a tool that fits its place has refused to
start from a deeper one. Checked, the tool must answer `version --json` as an
installed runtime and have the `service` command; a release without it is
reported as such, removed again, and nothing installed before has changed. A
version directory that is already there and answers is never replaced,
because a service may be running from it. On Windows with long paths
switched off, the result says how many of the tool's files lie beyond the
limit under the account name and names the remedy, as the tool's own
installer does.

The application and the command on `PATH` use the tool through `current`. A
workspace the application installs therefore records an interpreter path
through the link, and an upgrade installs a new version directory and moves
the link.

## States

The application shows each workspace in exactly one state. It adds no state
of its own: every application state corresponds to a state or a condition
that `crystal-lattice service status` reports, and they always agree. Where
the report carries a detail (preparing plugins, failed, needs attention), the
application shows that detail.

| Application state | Reported state | When | Text | Actions |
| --- | --- | --- | --- | --- |
| Preparing plugins | `starting`, with a startup phase | The server reports a phase that checks or installs plugins | "Preparing plugins: <plugin> (3 of 12)", or "Installing plugin: <plugin> (3 of 12)" while it installs one | Stop, Restart, Logs |
| Starting | `starting` | The server is up, no phase is reported, and it has not answered yet | "Starting… (12 s)" | Stop, Restart, Logs |
| Running | `running` | The server answers its health check | "Running on <address>" | Stop, Restart, Copy address, Logs; Open when the server offers the web application |
| Not answering | `degraded` | The server is up and does not answer, with no phase reported | "Not answering; see the log" | Stop, Restart, Logs |
| Stopped | `stopped` | The service is installed and no server runs | "Stopped" | Start, Restart, Logs |
| Failed | `failed` | The server's last run ended with an error | "Failed (exit status <n>); see the log" | Start, Restart, Logs |
| Needs attention | a reported condition | The service cannot run as it is: the recorded runtime is gone, the folder is gone, the port is in use, the command-line tool is missing, or the service is not registered with the operating system (a failed installation keeps its definition) | "Needs attention: <reason>" | Logs, Remove, and the repair the reason names |

The state is always written out; color is an addition for the window, never
the only sign.

A workspace whose recorded runtime is gone offers **Reinstall the service**:
the application runs `crystal-lattice service reinstall --name <name>`, which
installs the service again from its own definition with the tool in use and
keeps the folder, the environment, the log level, and every option.

**Connect…** comes first in every state, including the ones in the table.

## Rules the application follows

- It never runs a server. Every server operation is a `crystal-lattice
  service` command.
- It may be quit at any time without affecting any server.
- It asks for no administrator rights and never elevates.
- A failed action shows the message from `crystal-lattice` and a way to the
  log. The application does not reword an error.
- The window makes no network request. The application downloads one thing,
  the command-line tool's archive, and only when the user chose **Install**.
  A bridge address is checked, set, and signed in to only through the
  command-line tool. Web pages open in the default browser.
- It changes nothing in a workspace's folder.
- It holds no bridge address of its own: the address lives in the user's
  configuration, and the demonstration bridge's address is asked of the tool.

## Settings and files

| Setting | Content |
| --- | --- |
| Command-line tool | The chosen location, when the user chose one |
| Start at sign-in | Whether the application opens at sign-in. Asked at the first run and in the settings. Off until the user says otherwise, except in the combined installer, where it is on until the user says otherwise |
| First run done | Whether the first run has been completed or skipped |

The application keeps its settings in its own data directory, apart from
`.crystal` and from the installed program. The bridge address is not a
setting of the application: it is `application.bridge_url` in the user's
configuration, changed through the command-line tool.

## Not in the first version

- Chat, a transcript, or any part of the web UI inside the application.
- Running a server from the application.
- Managing plugins or editing provider credentials.
- A bridge address per workspace. One bridge serves the computer; a
  workspace installed by hand with `--bridge-url` keeps that address, and
  `status` shows the address in use.
- Changing a workspace's folder or name after it was added; remove it and
  add it again. The exceptions are changed in place, through `service
  reinstall`: how the workspace can be reached, its two names, and the log
  level (in the log view).
- Updating the application from within the application.
- More than one window, and languages other than English.

## Open points

None. The two that were here are built: "Reinstall the service" through
`crystal-lattice service reinstall`, and "Needs attention: the port is in
use" from the status document's `port_in_use`.

Decided since this specification was confirmed: starting at sign-in is off
when the application comes alone and on in the combined installer, and is
asked at the first run; there is no limit for one plugin's installation; one
bridge serves the computer and its address lives in the user's
configuration; automatic discovery is marked experimental; a way of
connecting is turned on through `service reinstall` after a question,
because the server restarts; the demonstration bridge's address is offered
through **Use default** and never filled in silently.

## Acceptance examples

- Marion installs the combined installer, opens the application, chooses a
  folder, and watches the workspace reach "Running on 127.0.0.1:9000". She
  quits; the server keeps running. After signing in again, the tray says
  "Running".
- A workspace's first start has to download many plugins. The tray shows
  "Preparing plugins: codex-tools (7 of 12)" for several minutes. Marion
  chooses Stop, then Start, and both work; the log shows what the server was
  doing.
- The command-line tool Marion's workspace was installed with is removed by
  hand. The workspace shows "Needs attention: the command-line tool it was
  installed with is gone", and **Reinstall the service** makes it run again.
