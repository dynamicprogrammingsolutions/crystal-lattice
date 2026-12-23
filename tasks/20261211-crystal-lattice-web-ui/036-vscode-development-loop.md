# VS Code development loop

A testing window for the VS Code shell, started from VS Code or from the
terminal, in which a change to the page appears without a build or a reload,
and a change to the extension's own code applies with a reload.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md

## Requirements checklist

- [x] R1. A testing window that runs the extension from the sources opens
  from VS Code, with one launch configuration, and from the terminal, with
  one command of the package.
- [x] R2. While the page's development server runs, a change to the sources
  of the page (the page or the shared UI, stylesheets included) appears in
  the open testing window without a build and without a reload, and the page
  keeps its state.
- [x] R3. A change to the extension's own code applies in the same testing
  window with "Developer: Reload Window" and no build started by hand.
- [x] R4. The packaged build does not change. The page of the package loads
  nothing but the extension's own files and opens no connection; the
  development page exists only while a development address is set.
- [x] R5. The development page admits its development server, and only it:
  loopback, for what the server serves and for the connection that carries
  its updates. Any other address is refused when the window opens.
- [x] R6. The README and the agent notes of the VS Code package, and the root
  task file, describe the loop.

## Supporting details

**Facts (2026-12-19)**

- The page's build already uses Vite's React plugin (`vite.webview.config.mts`),
  root `src/webview`, entry `./main.tsx`, so refresh that keeps a component's
  state is available in development.
- The extension composes the page's HTML itself (`src/webviewHtml.ts`), since
  VS Code does not serve the build's folder. Vite does not write the page in
  development, so its client and the React refresh preamble are included by
  hand (as [the starter that copied it from VSCode Front Matter](https://github.com/jallen-dev/vscode-react-starter)).
- Continue does not hot-reload the page inside its extension: its guide says
  changes to `core` or `extensions/vscode` are included by reloading the host
  window; its launch configuration builds before opening the window
  ([guide](https://github.com/continuedev/continue/blob/main/CONTRIBUTING.md),
  [launch](https://github.com/continuedev/continue/blob/main/.vscode/launch.json)).
- The server must listen on a fixed address named in the policy. `127.0.0.1`,
  not `localhost`: in a webview `localhost` can resolve to the IPv6 address
  while the server listens on the IPv4 one ([Zoo-Code 1589](https://github.com/Zoo-Code-Org/Zoo-Code/pull/1589)).
- VS Code's tasks of this repository live in the root `.vscode/tasks.json`
  (tracked); there is no launch configuration at the root.
- The test harness starts VS Code with the environment of the test process,
  so a test can set the development address.

**Decisions (2026-12-19)**

- The address is set by one variable, `CRYSTAL_LATTICE_WEBVIEW_DEV_SERVER`,
  read by the extension when it composes the page. The default port of the
  page's server is 5174, so that it does not collide with the web shell's.
- The development page is a second composition of the same function, not a
  second page. The built page's composition is unchanged.
- Root tasks are named `VS Code: …`, beside the existing `Server: …` and
  `Mobile: …`.

## Execution plan

Status: Approved

Approved by the user on 2026-12-19 ("go"), after the plan was shown in the
conversation.

### Design

- **The page's build configuration** gains the settings of its development
  server: `127.0.0.1`, port 5174, strict, and the same address for the
  connection that carries updates.
- **`renderWebviewPage`** takes an optional `devServer`. With it, the policy
  admits that origin for scripts, styles, and fonts, and one connection: the
  WebSocket of that origin; the scripts are the server's client, the React
  refresh preamble (inline, with the page's nonce), and the entry. An
  address that is not `http://127.0.0.1:<port>` throws.
- **`attachWebviewHost`** reads the variable; when it is set, the page does
  not need the build's manifest.
- **Scripts** of the package: `dev` (the page's server and the extension's
  watcher), `dev:webview`, `watch`, `watch:extension`, `watch:webview`,
  `test-window` (build, then open VS Code with the extension from the
  sources and a scratch profile under `/tmp`).
- **The root `.vscode`**: a `launch.json` with two configurations, "Crystal
  Lattice: testing window" (built page) and "Crystal Lattice: testing
  window, page live" (starts the page's server first); tasks `VS Code:
  Build`, `VS Code: Page server`, `VS Code: Watch extension`.
- **Tests.** Unit: the development composition (what it admits, the nonce on
  the preamble, a refusal of any other address) and the built composition
  unchanged. End to end: the suite starts the page's server, launches VS
  Code with the variable, finds the page served from the server, changes a
  stylesheet, and finds the change in the page without a reload, with a mark
  set on the page beforehand still there.

### Implementation decisions and open questions

- None open. The port and the name of the variable are local choices.

### Documentation

- The README of the VS Code package: a section on the loop.
- The agent notes of the VS Code package: the commands, and the rule that the
  packaged page never names the development server.

### Task checklist

- [x] 1. The page's server settings, the development composition, and the
  variable in the host.
- [x] 2. The scripts, the two helper scripts, the root tasks, and the launch
  configurations.
- [x] 3. The unit tests and the end-to-end test.
- [x] 4. The documents.
- [x] 5. Verification on the final sources, and the notes.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| R1 | **Open: the user's run.** The files exist (`.vscode/launch.json`, `.vscode/tasks.json`, the `test-window` script). The end-to-end test launches VS Code with the same arguments, the development path and the variable, and the window runs the extension. The two ways of opening it, **F5** and `npm run test-window`, are to be run once by the user. |
| R2 | `serves the page from the development server, and a change to a stylesheet reaches the open page` (end to end): the page's sources list the server's entry, a stylesheet of the shared UI changed, the change is read from the page, and a mark set before it is still there. With the one connection removed from the policy, and built, the test fails. |
| R3 | The extension's watcher rebuilt on a change (its own messages: `[watch] build started (change: "src/extension.ts")`, then `build finished`); the page's watcher too. Reload Window then applies it (VS Code's own behavior). |
| R4 | Against the installed VSIX: 3 end-to-end tests pass, the one of the live page is skipped; the built page's test keeps finding only the extension's own files and no connection. The unit test `keeps the built page as it was while no server is set`. |
| R5 | Four unit tests of the development composition: what each directive admits, the nonce on the preamble, five refused addresses, and the built page unchanged. |
| R6 | The README ("Try changes in a testing window"), the agent notes ("The development loop"), the tasks `VS Code: …` in the root task file. |

## Implementation Notes

**Found while building (2026-12-20)**

- **The webview's origin is not a local one.** The dev server must answer
  `vscode-webview://…`, and Vite answers other origins only with
  `server.cors` on; without it the page asked for its three scripts and
  stopped. The server listens on loopback only.
- **The extension's watcher stops by itself when its input is closed**, and
  says so only at its normal verbosity: `--watch=forever` is the mode a task
  can rely on.
- **The build is quiet on purpose**, so the task that watches the extension
  cannot wait for a line; it is a long-running task, and the one that serves
  the page waits for Vite's `ready in`.
- In the harness, a conditional test is `it.runIf(condition)(…)`; the
  four-argument `it.skip(condition, …)` was read as a plain skip.
- The fallback that opens the view by its entry in the activity bar looked
  for text; the entry has a label only. It is found by its label now.

**A mistake of mine, caught:** the first run of the deliberate break passed,
because the test was run without the build before it, and the window ran the
previous build. Built, the break fails the test.

**Later the same day: the test met a person's server.** With the user's own
`npm run dev` running, the end-to-end test could not start a server: Vite
refuses a second one for the same project, whichever port it is given. The
test now takes a port of its own (`CRYSTAL_LATTICE_PAGE_SERVER_PORT` moves
the server's port), and when Vite names another server for this project, the
test uses that one and leaves it running.

## Completion Notes

**Outcome.** The loop is in place and proven where a test can prove it: the
live page (end to end, with a deliberate break), the watchers (their output),
the packaged page unchanged (the suite against the installed VSIX), the
policy of the development page (unit). 76 unit tests, 4 end-to-end tests
from the sources, 3 and one skipped against the VSIX.

**R1, confirmed by the user (2026-12-20):** `npm run test-window` "works
well". With F5 the page got no answer: the debugger is the reason (the user's
finding). F5 attaches one to the extension host, which pauses that host on an
uncaught exception; the tasks `VS Code: Testing window` and `VS Code: Testing
window, page live` now open the window without one, and the README says to
prefer them. Not reproduced by me: a window with the extension from the
sources, with either page, connected on the test build and on the user's own
VS Code 1.151.0 with a throwaway profile.

**Still open:** a commit when the user asks. One timing hiccup seen once in
the third end-to-end test (the title-bar button not there yet at 3.6
seconds); it passed in every other run of the day.

## Post-completion follow-up

**2026-12-21, at the user's request: an install step.** The package script
`install:extension` packages the extension and installs the VSIX into VS
Code through its command line; the root script is `vscode:install`, and the
task `VS Code: Install the extension` runs it. The VS Code to install into
is `VSCODE_EXECUTABLE`, else the application at its usual place on macOS,
else `code` on the `PATH`; the build under `.vscode-test` is never used.
Verified: the message without a VSIX; the packaging (a VSIX of 1,128,277
bytes); the arguments and the final message against a stand-in for the
command line. Not run against the user's VS Code, by choice: that installs
a development build into their editor.

- **The live-development-server test failed again in a full run
  (2026-12-21).** In the five-test end-to-end run it did not open the view
  within its 44 seconds; alone, on the same build, it passed in 7 seconds.
  Third time it is seen: always in a full run, never alone. Candidate fix:
  find what the earlier tests leave behind (a development server still
  running, or a cold pre-bundling of the page's dependencies) and make the
  test wait for that condition, or give the page a longer limit when it is
  served by the development server.

