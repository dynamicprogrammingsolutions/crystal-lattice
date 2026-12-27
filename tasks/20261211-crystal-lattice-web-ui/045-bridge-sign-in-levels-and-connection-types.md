# Two levels of a bridge sign-in, and every connection type in every shell

A later follow-up, recorded on the user's word on 2026-12-26, first for VS
Code and Electron. A bridge sign-in has two levels: as a client, to reach
other servers through the bridge; and on behalf of the server the shell is
already connected to on the same computer. And every shell supports every
connection type eventually, while a type that would mostly confuse an
ordinary user in that shell is not put in their way.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md

Depends On: tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md (the sign-in as a client, built)

Depends On: tasks/20261211-crystal-lattice-web-ui/150-action-results-and-login.md (what a plugin's login action shows and does; the second level rides on it)

Depends On: tasks/20261211-crystal-lattice-web-ui/038-desktop-shell-connection-modes.md (the desktop app's connection types, from the app shell)

## Requirements checklist

- [ ] R1. A bridge sign-in has two levels, and VS Code and Electron offer
  both: (a) as a client, to connect to other servers through the bridge; and
  (b) on behalf of the server the shell is already connected to on the same
  computer, so that this server belongs to the account.
- [ ] R2. Every shell supports every connection type eventually.
- [ ] R3. A connection type that mostly makes no sense in a shell is
  supported but not easily accessible to an ordinary user, who may be
  confused by it. The user's example: in VS Code, connecting to servers
  running on other computers through the bridge, or by automatic discovery.

## Open requirement questions

- **Q1. Does the second level come to the Web app too?** The user named VS
  Code and Electron first. A page the server serves itself (`--web`) is
  connected to that server, so the case exists there.
- **Q2. Which types are kept out of the ordinary user's way, in each shell,
  and how are they reached?** One case is given (R3's example). The rest,
  and the door they sit behind (a setting, an advanced list, a command), are
  proposed when this is planned.
- **Q3. The second level when the connected server already belongs to an
  account, or is registered under another one.** Replace, refuse, or ask?
  Not said; not to be invented.
- **Q4. Does this subtask gate the task's completion?** The user called it
  "a later follow-up". `Q13` of the parent asks the same of `100` to `230`.

## Supporting details

**The user's words (2026-12-26), as the request.** "Bridge login have two
levels: they may log in to connect as a client to connect other servers via
bridge, and they may log in in behalf of the server they already connected on
the same computer. Also, all shells should eventually support all connection
types, but not all of them should be easily accessible for ordinary users as
they may confuse them, for example most of them time it doesn't make sense to
use the VSCode extension to connect servers running on other computers via
bridge or automatic discovery."

**Facts**

- The first level exists in the three shells (`040`; `WUI-016` for Electron,
  `WUI-047` for VS Code). Each shell offers the types that suit it today, as
  the requirement "Each shell offers the connection types that suit it, and
  says which" of `040` records.
- The server has a surface for the second level already. Started with
  `--bridge-url` or `--enable-bridge`, it runs a bridge client and publishes
  its own sign-in condition as an application notification: "Bridge sign-in
  required", with the action "Log in to bridge", and "Bridge sign-in in
  progress"; the notification resolves when the server is authenticated. The
  action invokes the UI element `bridge_login` of the plugin `bridge_auth`
  (type `application_browser_auth`)
  (`application/python/agent_terminal_app/bridge_login_notification.py`,
  `bridge_client.py`, and where `server.py` connects them).
- What a plugin's login action shows and does is `150`'s, with the steps that
  need the platform (a page in a browser, a callback) provided by the shell;
  its `Q1` names `bridge-auth-app`, and its `Q2` asks where the line with
  `040` lies. The two levels are that line.
- The desktop app's connection types, each provided by the app shell, are
  `038`'s: a direct address, discovery by multicast DNS, and the bridge. A
  plain page cannot discover (`038`; the spike of `040`).
- The parent lists "Bonjour discovery and the cloud and embedded connection
  kinds" as deferred from this task's completion. "Eventually" is the user's
  word here (R2).
- Account linking and hosted access contracts are the sign-in platform's:
  `tasks/20260821-modular-bridge-access-platform`, in the worktree
  `20261213-bridge-sign-in`, which is read for this task and never written.
- "Terminal and desktop-delegated server login can use the device grant"
  (`bridge-elixir/docs/authentik-deployment.md`).

**Boundaries, so that nothing is owned twice**

- `150` owns the mechanism: a plugin's login action, run from the UI to the
  end. This subtask owns where the second level appears in a shell's
  connection and account views, and how the two levels are told apart.
- `038` owns the desktop app's connection types and how the app shell
  provides them. This subtask owns the rule of R3, for every shell.

## What is not here yet

No execution plan. It is written when this subtask's turn comes: the answers
to the four questions above, the design, the steps, and the evidence.
