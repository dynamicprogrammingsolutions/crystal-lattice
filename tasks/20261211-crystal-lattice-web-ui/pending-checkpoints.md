# Pending checkpoints

What still waits for the user in this task, in one place. Each entry says in a
line or two what to do, and points to the task file that has the full detail.
Line numbers are those of 2026-12-23 and move as files grow; the names of the
sections do not.

Answer a checkpoint with "passed" or "accepted", or with what has to change
first. When one is answered, it is recorded in its task file and removed here.

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

## 1. `030`, the VS Code shell: second look, review, acceptance

Three checkpoints of its adjustment plan are due since 2026-12-21.

| Checkpoint | What you do |
| --- | --- |
| Second look | Install the build, open a folder of yours, and check: the text sizes under your own `window.fontSize` and `editor.fontSize`; the three pages of the action bar; the popovers for the message range and the agent choice; the editor tab, with a conversation completed in it. Judge whether the colors that follow your theme are good enough, in a light and in a dark one. |
| Specification review | Read the rows under "Layout model" and the thirteen rows under "VS Code platform" of the web UI specification; in the technical specification the sections "VS Code shell", "Layout model", "Theme tokens", "Adjustments after the first looks". |
| Completion acceptance | Say "accepted" once the two above passed. |

Full detail: `030-vscode-shell.md`

- The passage **How to pass them**, with the commands and the lists to read: under "Implementation notes of the adjustment plan" (around line 870).
- The checkpoint table of the adjustment plan (around line 766) and its Task checklist (around lines 814 to 816).
- The main plan's checkpoint 3, the first look and theme: looked on 2026-12-19; open only in whether the colors are good enough, which the second look decides (around lines 339 to 341).

## 2. `035`, Markdown rendering: first look, review, acceptance

Three checkpoints are due since 2026-12-21.

| Checkpoint | What you do |
| --- | --- |
| First look | In the three shells, with your own agents: a reply with a list, a table, a code block, a formula, and a link, watched as it streams. Click a link; in VS Code, click a file reference of the workspace. Each in a light and in a dark theme. |
| Specification review | The rows under "Message rendering" of the web UI specification; the sections "Message rendering" and "Adjustments after the first looks" of the technical specification; the README passages on Markdown. |
| Completion acceptance | Say "accepted" once the two above passed. |

Full detail: `035-markdown-rendering.md`

- The passage **How to pass them**: in the notes of 2026-12-21 (around line 648; the notes start around line 445).
- The checkpoint table (around line 569) and the Task checklist (around lines 625 to 627).

The two looks go together: one server, and one reply with a list, a table, code, a formula, and a link shows most of both.

**How to start the page for them** (your observation of 2026-12-25, answered):
the server picks its own port unless it is given one, and the development
page reaches a server through its proxy only. Start it with the address the
server prints:

```bash
CRYSTAL_LATTICE_DEV_API=http://127.0.0.1:<port> npm run web:dev
```

Or let the server serve the page itself, `crystal-lattice --web`, which is
checkpoint 4 below as well.

## 3. `036`, the VS Code development loop: your own run

The files exist and the end-to-end test passes; whether the loop serves you in a
working session is yours to say.

Full detail: `036-vscode-development-loop.md`, requirement R1 (around line 122).

### Observation

VS Code opens well in /Users/ferenci84/Dev/Mine/ai-agent-platform/.

## 4. `040`, the web flag: a real browser opening

The tests never open a browser on the machine that runs them. One start of
`crystal-lattice --web` by hand shows the real opening.

Full detail: `040-web-connections-and-delivery.md`, the notes of 2026-12-23 on
the `--web` flag, paragraph "Not run".

## 5. `040`, the sign-in by hand: the desktop application, and VS Code

The tests open a scripted browser in place of the system's, so two things
are yours to see: the sign-in page opening in your own browser from the
desktop application, and, in VS Code, the operating system handing the
return to the running editor. In VS Code this is the one step no test
exercises.

**How to start them for you.** Bring the local sign-in environment up and
leave it: `python bridge-elixir/deploy/tests/local_sign_in_env.py up` (prints
the bridge's address; `down` removes it).

- Desktop: `CRYSTAL_LATTICE_BRIDGE_URL=<the bridge's address> npm run
  electron:dev`, then **Sign in** in the Connection tab.
- VS Code: `npm run vscode:install` packages the extension and installs it
  into your VS Code (the publisher is now `dynamicprogrammingsolutions`);
  reload the window, set `crystalLattice.bridgeUrl` to the bridge's address,
  open the view, and press **Sign in**. The return address is registered by
  the environment's provider blueprint.

The test user's name and password are in `.crystal/local-sign-in/env`, the
ignored file the environment writes when it comes up; they are in no tracked
file.

Full detail: `040-web-connections-and-delivery.md`, the notes of 2026-12-26
on the Electron and the VS Code sign-in.

## 6. `040`, the published app: a sign-in by hand

Open **https://app.crystallattice.dev** in a browser and press **Sign in**.
Sign in with an account of the hosted provider (username or email, Apple, or
Google). Expected: the provider returns to the app, the account is shown
with its servers, one can be connected, and its sessions can be read and a
new one created. That last part, a write through the hosted bridge, is what
the bridge's update of December 29 made possible. Everything up to the
provider's sign-in page is proven by a machine; the sign-in itself needs an
account, so it is yours.

Detail: the note "2026-12-29: the delivery" in `040-web-connections-and-delivery.md`.

## Decisions

| Decision | The question | Full detail |
| --- | --- | --- |
| `Q13` | Do the subtasks `100` to `230` gate this task's completion? Recommended: they gate it, unless you name a cut. | `000-main.md`, "Open requirement questions", `Q13` (around line 157) |
| `Q7` | Does Electron supersede the React Native desktop line, and when is that app retired? Recommended: only after feature parity, as a separate decision. | `000-main.md`, `Q7` (around line 125) |
| The connection limit | An attempt that gets no answer ends after ten seconds. Keep that, raise it, or make it a setting? Not yet a numbered question. | `000-main.md`, the rule (around line 426) |
| `038` `Q1` | How multicast DNS is implemented in the desktop's main process. | `038-desktop-shell-connection-modes.md` (around line 27) |
| `038` `Q2` | The desktop app's own list of connection types. | `038-desktop-shell-connection-modes.md` (around line 31) |
| Two launch configurations | Keep both, the built page and the live page, or one? | `036-vscode-development-loop.md` (around lines 13, 43 to 50) |

## Approvals that will be asked for

| What | When | Full detail |
| --- | --- | --- |
| The rewritten plan of `050` | Before the release pipeline is built | `050-release-lifecycle.md`, "Execution plan" (around line 82) |
| The delivery of the Web app on `app.crystallattice.dev` | Before anything is applied to the public domain | `040-web-connections-and-delivery.md`, the step "Set up delivery" |

## When their turn comes

- `145`: the list of defects is confirmed by you before anything changes
  (`145-notification-errors-in-rn-apps.md`, around lines 54 and 76).
- `100`: the inventory decides the order of `110` to `160`.
- The hosted bridge needs the version that admits `Idempotency-Key` before
  the published app can write (`040-web-connections-and-delivery.md`, "For
  the delivery", 2026-12-24).
- The bridge's suite fails one test older than this work: the CloudFront edge
  template names none of the bridge's headers
  (`040-web-connections-and-delivery.md`, "Seen on the way, not of this
  task", 2026-12-24).

## Answered since this list began

- 2026-12-23, the three of the sign-in core: it lives in the shared SDK;
  browser credential storage is acknowledged; the mobile app keeps its own.
- 2026-12-24, the bridge's allowance of `Idempotency-Key`: added, with tests.
- 2026-12-25, the return route of the sign-in: `/sign-in`, one level deep.
- 2026-12-25, the Electron and VS Code sign-in: the publisher is
  `dynamicprogrammingsolutions`, the extension `crystal-lattice`, and
  Electron receives the return on a loopback port
  (`040-web-connections-and-delivery.md`, 2026-12-25, late).
- 2026-12-25, the sign-in tried by hand: checked by the user.
- 2026-12-25, your observation under the two looks: the development page
  could not reach the server, and said `Failed to fetch`. The page now names
  the cause and a way that works, and the dev server says where it forwards
  the API (`040-web-connections-and-delivery.md`, 2026-12-25, night).
