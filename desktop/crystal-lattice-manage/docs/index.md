# Crystal Lattice Manage

Crystal Lattice Manage keeps a server running for each of your Crystal
Lattice workspaces. The server starts when you sign in and restarts after a
crash, whether or not the application is open.

Sections marked **Not implemented** describe what is coming; the others
describe the application as it is.

## Install

> **Not implemented.**

On Windows, run the installer. On macOS, open the disk image and drag Crystal
Lattice Manage to Applications. On Linux, install the package for your
distribution.

The installer is available in three forms: the application alone, the
`crystal-lattice` command-line tool alone, or both together. Take the one
with both if you are not sure; it also works offline.

No administrator rights are needed. After installing, open Crystal Lattice
Manage from the Start menu or from Applications. Its icon appears in the
notification area on Windows, the menu bar on macOS, or the system tray on
Linux.

## First run

> **Not implemented.**

The first time it opens, the application asks for two things and then shows
how to continue:

1. **The command-line tool.** If `crystal-lattice` is installed, the
   application finds it and shows its version. Otherwise it offers to install
   it. When the installer included it, no download is needed.
2. **A first workspace.** Choose a folder. The application registers that
   folder's server as a service and starts it.
3. **How to connect.** The application shows the workspace's address for
   connecting the mobile app. If the server offers the web app, it also
   offers to open it.

You can skip either step and come back to it from the window.

Today the application finds a `crystal-lattice` that has the `service`
command and shows its version; if it finds only an older one, it says so.

## The menu bar icon, notification area icon, or tray icon

The icon's menu lists every workspace with its state, for example:

```text
iocharts    Running on 127.0.0.1:9000
    Stop
    Restart
    Logs
    Copy address
    Remove…
demo    Stopped
    Start
    Restart
    Logs
    Remove…
--------------------------------
Add workspace…
Show workspaces
--------------------------------
Quit Crystal Lattice Manage
```

The actions shown are the ones that apply in that state. Quitting the
application closes only the application. Workspace servers keep running.

## The workspaces window

The window lists the workspaces with their folder, state, and address. Each
row has buttons for start or stop, restart, logs, and remove. A line at the
top shows which command-line tool is in use and its version, with a button to
choose another.

### Add a workspace

1. Choose **Add workspace…**.
2. Choose the folder. The name is filled in from the folder.
3. Optionally set a port. Leave it empty and a free one is chosen.
4. Optionally switch on **Other devices on this network can reach it**, or
   **Advertise it on this network**.
5. Choose **Install and start**.

The application then shows what the server is doing until it runs:

```text
Installing the service…
Preparing plugins: claude-tools (3 of 12)
Starting…
Running on 127.0.0.1:9000
```

Preparing plugins can take a long time the first time, especially when many
have to be downloaded. You can stop or restart the workspace at any moment,
and **Logs** shows what is happening. You can also close the dialog with
**Continue in the background**; the workspace stays in the list.

### Remove a workspace

Removing a workspace stops its server and removes its service. The folder
and everything in it, including its `.crystal` directory, are not changed.
The application asks before it removes.

## States

| State | Meaning | What you can do |
|---|---|---|
| Preparing plugins | The server is checking or installing the plugins it needs, and names the current one. | Stop, restart, logs |
| Starting | The server is up and has not answered yet. | Stop, restart, logs |
| Running on `<address>` | The server answers on that address. | Stop, restart, copy address, logs |
| Not answering | The server is up but does not answer. | Stop, restart, logs |
| Stopped | The service is installed and no server runs. | Start, restart, logs |
| Failed | The server's last run ended with an error. | Start, restart, logs |
| Needs attention | Something prevents the service from running, for example the command-line tool it was installed with is gone, the folder is gone, or the port is in use. The reason is shown. | Logs, remove |

The text in the application is the text `crystal-lattice service status`
reports.

## Logs

**Logs** opens two logs of a workspace, each following the log while open:

- **Service log**: what the supervisor and the server print, which is what
  you would have seen at a terminal.
- **Application log**: what the server writes for diagnosis. It holds more
  than the service log. It is not offered when the workspace's server writes
  none.

**Open log file** opens the shown log with the default application.

### The log level of a workspace

In the log view, choose the workspace's log level: the server's default, or
`DEBUG`, `INFO`, `WARNING`, or `ERROR`. Each workspace has its own level, so
one can log debug detail while the others stay quiet. The level applies when
the server starts again; the view says so, and **Restart** is next to it.

## Settings

> **Not implemented.**

- **Command-line tool.** Which installation the application uses.
- **Start at sign-in.** Whether the application opens when you sign in.

## When something goes wrong

Every failed action shows the message from `crystal-lattice`. The workspace's
logs are one click away in its row.

## Related

- [Running the server as a service](../../../application/python/docs/service.md):
  the commands the application uses.
- [Logging](../../../application/python/docs/logging.md): what each log
  holds, and the levels.
- [Install Crystal Lattice](../../../application/python/docs/installation.md):
  installation without the application.
