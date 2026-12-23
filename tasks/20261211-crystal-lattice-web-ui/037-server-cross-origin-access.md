# Server cross-origin access

Make the local server answer browser cross-origin requests from the origins
it is told to trust, and from no others, so that a Web app served from another
origin can connect to it directly. Off by default.

Taken over from `040-web-connections-and-delivery.md` (2026-12-20), which held
the server's part in its third requirement and keeps what the browser does.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Feeds: tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md

## Requirements checklist

- [x] R1. Off by default. Without the setting, the server answers
  cross-origin requests as it does today: it sends no CORS headers.
- [x] R2. Explicit origins. The server is told which origins to trust (local
  addresses and the Web app's subdomain among them, as the user decides per
  installation), and it answers the preflight and sends
  `access-control-allow-origin` only for those; any other origin is refused
  as today.
- [x] R3. Only what the client uses. The methods and the request headers are
  limited to those of the shared SDK's API; cookies are not admitted.
- [x] R4. A wildcard only when asked for by name, and then the server says so
  when it starts: a page on an allowed origin can send prompts, and prompts
  can run tools.
- [x] R5. Proven and described: a test of the setting, tests of the server
  with an allowed and a refused origin, and the server's documentation.
- [x] R6. Ready for `--web`. The server's flag that serves the Web app from
  its own origin (delivered by `040`) adds that origin to the trusted ones
  by itself; this task provides the place where it does so.

## Decisions of the user (2026-12-20)

- **Q4 of the parent, the policy:** configurable, so that local addresses and
  the Web app's subdomain can be allowed explicitly; `--web` configures it
  automatically (R6).
- The Web app is delivered from a separate subdomain of `crystallattice.dev`
  (Q3 of the parent). Name confirmed by the user: `app.crystallattice.dev`.

## Supporting details

**Facts (2026-12-20)**

- `application/python/agent_terminal_app/server.py` has no cross-origin
  support: nothing admits an origin, and no preflight is answered. The
  application is created as a module-level `app = FastAPI(...)` (line 70).
- The server's settings come from its command line (`__main__.py`, with
  `--host` and `--port`) and from environment variables named
  `CRYSTAL_LATTICE_*`.
- In development the Web shell needs none of this: its dev server proxies the
  API, which keeps requests same-origin. A built Web page served from
  another origin does.
- The bridge HTTP router already answers the CORS preflight for its own
  routes (2026-12-13); this task is about the agent server, not the bridge.
- The server's command line (`__main__.py`) is being changed in another
  worktree (`20261218-first-run-install-and-start`, 2026-12-20). The change
  here is additive (one argument), and it will meet that work at merge.

## Execution plan

Status: Approved

Approved by the user on 2026-12-20; the name `app.crystallattice.dev`
was confirmed on the same day.

### Design

**The setting.** One command-line flag, `--cors-origins`, and one environment
variable, `CRYSTAL_LATTICE_CORS_ORIGINS`: a comma-separated list of origins
(`scheme://host[:port]`, no path). The flag wins over the variable. Each
entry is checked when the server starts; one that is not an origin stops the
server with a message that names it. The literal `*` is the wildcard: it is
admitted only written as such, and the server prints a warning with it.

**What the server does with it.** The application adds the CORS middleware
of its framework only when the list is not empty. The middleware gets the
list of origins, no credentials (cookies), and exactly the methods and
headers the shared SDK's API uses, read from the SDK's transport during the
first step and fixed in one place. For a listed origin the preflight is
answered and the response carries `access-control-allow-origin`; for any
other origin nothing is added, which is the refusal of today.

**The place for `--web`.** The list is computed by one function that takes
the server's settings and returns the trusted origins. The flag that serves
the Web app (`040`) will put the server's own origin into the settings, and
the function adds it; nothing else is needed there.

**Compatibility.** Without the setting, no middleware is added and the
responses are byte-for-byte those of today. The SDK is not changed.

### Steps

- [x] Read how a command-line option reaches the application today (the
  `--host` and `--port` path), and list the methods and headers the SDK's
  transport sends.
- [x] Add the setting (the flag, the variable, their precedence, the check
  of each entry, the warning for the wildcard) with unit tests.
- [x] Add the middleware behind the setting, the function that computes the
  trusted origins, and the line at startup that names them.
- [x] Test the application through its HTTP surface: an allowed origin (the
  preflight and a request), a refused origin, and no setting; one of them
  against a server started on a port.
- [x] Document the setting where the server's command line is described, and
  in the Web shell's README (a built page needs it, a proxied one does not).
- [x] Run the application suite, the new integration test with its marker,
  `ruff`, `black`, and `pyright` on the two changed files.

### Implementation decisions and open questions

- **Where the change is made (recommendation: here, in this worktree).** It
  is small and additive, and it is needed before `040` can be checked from a
  browser. It will meet the other worktree's changes to the command line at
  merge; both add arguments.
- **The header for a public page that calls a local address.** A page on the
  subdomain that calls a server on a local network may be asked by the
  browser for one more permission header (`access-control-allow-private-
  network`). The spike of `040` records whether it is needed; if it is, it
  is added here, behind the same setting. Not built now.

### Documentation

- The server's command-line reference or README: the flag, the variable,
  their precedence, the wildcard's warning.
- `web/crystal-lattice-web/README.md`: one paragraph on when a built page
  needs the setting.
- The main task and `040`: the completion of this task.

### Task checklist

- [x] Setting added, with unit tests
- [x] Middleware, the computing function, and the startup line added
- [x] Tests through the HTTP surface pass (allowed, refused, none)
- [ ] Integration test against a started server passes, with its marker - **blocked, see below**
- [x] Documentation updated
- [x] Suite, lint, format, and type-check pass - in part: see the notes

### Requirement verification

| Requirement | Evidence |
|---|---|
| R1, off by default | The HTTP-surface test with no setting: no `access-control-*` header on a request with an `origin` header |
| R2, explicit origins | The HTTP-surface tests: the preflight is answered and the header is sent for a listed origin; neither for another |
| R3, methods and headers | The unit test of the middleware's configuration: the exact lists, no credentials; the preflight of a method outside the list is refused |
| R4, wildcard | The unit test of the setting: `*` is read only as such; the startup line is checked in the test of a started server |
| R5, proven and described | The tests above; the documentation steps ticked |
| R6, ready for `--web` | The unit test of the function that computes the trusted origins, with an origin given the way `--web` will give it |

## Implementation Notes

**Where the middleware is applied (a finding of the first step).** The plan
said the application reads the environment when it is imported. That is not
enough: `main()` imports the application module early, before the flag is
known, and starts the server through `run_api` (server alone) or its own
runner (a console with a server). So the setting is applied in three places,
harmlessly more than once:

- at import, for a runner that imports `agent_terminal_app.server:app` itself;
- in `run_api`, from the environment, for the server alone;
- by `enable_cors`, called in `main()` after the flag is published, for a
  console with a server.

`apply_cors` applies the same origins once only. The framework keeps the most
recently added middleware outermost, so a preflight is answered before the
application's operation gate sees it.

**The files.** `agent_terminal_app/cors.py` (new), `server.py` (+25, -1),
`__main__.py` (+41), `tests/test_server_cors.py` (new, 24 tests), the two
READMEs.

**What the tests prove, and what not.**

- 24 unit and component tests pass (`pytest application/python/tests/test_server_cors.py`),
  including the real application through its HTTP surface with an allowed, a
  refused, and no origin, and both server-starting paths.
- The test against a started server (`-m integration`) **does not pass here,
  for a reason outside this task**: on a fresh workspace the server exits with
  `plugin_descriptor_missing` for `plugins/tool-schema-control/agent_plugin.json`
  before it serves. In this worktree that plugin's folder holds `docs` only.
  Not verified by a start without the flag; the failure is in the
  application's configuration resolution, which this task does not touch.
- Two facts of this machine for whoever runs that test: `timeout` is not a
  command on macOS; the first-run plugin install of a fresh workspace took
  two minutes (the test waits four).

**Two slips of mine, repaired.** A test let the flag's publication write the
real environment and restored nothing, so the variable stayed set for later
tests; it now establishes a tracked state first. And I asserted the order of
the middleware list the wrong way round before reading how the framework
keeps it.

**The verification, in full (2026-12-20).**

- `ruff` and `black` pass on the new files. In `server.py`, `ruff` reports two
  functions defined twice, at lines far from this change; they were there
  before. `pyright` run through `npx` cannot see this environment's packages
  and reports the `fastapi` and `uvicorn` imports unresolved in the test file,
  which the server module marks the same way.
- The 24 unit and component tests pass alone, and after the cloud runtime
  tests. They load a private copy of the real server module each time, so the
  module the other tests share is not touched (an earlier version reloaded it,
  which was wrong).
- **Fifteen tests of the server's own files fail in this environment before
  and after this change** (15 failed, 66 passed, with the change set aside
  and with it in place): `test_cloud_agent_runtime.py` after the big server
  test file, and then any application created later in the process, with
  `Configuration resolution failed` and, as a consequence, end-of-stream
  errors. The same defect as the fresh-workspace start: the first-run plugin
  `tool-schema-control` has no `agent_plugin.json` in this worktree. Six of
  this task's tests fail only when run after that group, for that reason.
- **The application suite's default selection did not complete**: it stopped
  advancing at 50 % in `test_feature_plugin_context_enrichment.py` (over
  twenty minutes without a result). That file passes alone (10 tests in
  0.14 s). The file `test_claude_instruction_profiles.py` cannot be imported
  here (`feature_system_message` is not installed). Neither is touched by
  this change; both are reported to the user.

## Completion Notes

**Outcome.** The server answers browser cross-origin requests from the
origins it is told to trust, and from no others; off by default. The setting
is `--cors-origins` or `CRYSTAL_LATTICE_CORS_ORIGINS`, a comma-separated list
of origins; the flag wins; an entry that is not an origin stops the server;
`*` is admitted only as written, with a line at startup. Only the SDK's
methods and headers are admitted, and no cookies. `--web` has its place: the
setting is applied again before serving, once.

| Requirement | Evidence |
|---|---|
| R1 | `test_without_the_setting_the_application_admits_no_origin` |
| R2 | `test_an_allowed_origin_is_admitted`, `test_another_origin_is_refused` (the real application) |
| R3 | `test_the_middleware_is_given_the_origins_and_nothing_wider`, `test_a_method_the_client_does_not_use_is_refused` |
| R4 | `test_the_wildcard_is_read_only_as_written`, `test_the_line_that_names_the_setting`, `test_the_flag_is_published_for_the_application` |
| R5 | The tests above; "Cross-origin access" in `application/python/README.md`; a paragraph in the web shell's README |
| R6 | `test_trusted_origins_are_those_configured_then_the_servers_own`, `test_the_application_can_enable_it_before_it_serves`, `test_the_server_alone_applies_the_setting_before_it_serves` |

**Not verified.** The test against a server started on a port
(`-m integration`): a fresh workspace's server exits before it serves, on
the missing plugin descriptor described above. Run it once that is fixed.

**Changed after completion (2026-12-21), on the user's report.** With the
page at `http://127.0.0.1:5173` and the server on 9000, connecting and the
session list worked, and creating a session did not: the browser's preflight
of the `POST` got a 400. Replayed by hand, the server answered `Disallowed
CORS private-network`: Chrome sends `access-control-request-private-network`
for the first request that needs a preflight, even between two local
addresses. The same preflight also asks for `idempotency-key`, which the SDK
sends on every request that changes something. Both are admitted now:
`allow_private_network` is on for admitted origins (it matters for no
other), and `Idempotency-Key` is in the allowed headers. The test
`test_the_preflight_of_the_request_that_creates_a_session_is_answered`
replays that preflight as Chrome sends it; 26 tests pass.

**Confirmed by the user (2026-12-21), after restarting the server:** from
the page at `http://127.0.0.1:5173`, connecting to `127.0.0.1:9000` and
creating a session with the `+` work. That is the end-to-end evidence of
this task from a real browser; the automated test against a started server
stays blocked here by the missing plugin descriptor.

## Post-completion follow-up

- **The started-server test's failure of 2026-12-20 is explained and gone
  (2026-12-23).** The server was not at fault: the test launcher started it
  with whichever `python` came first on the path, here the main checkout's
  environment, whose Starlette knows no `allow_private_network`, so every
  request got a 500. The launcher uses the interpreter of the test run now,
  and the test passes.
- **A regression of this task, found and fixed on 2026-12-23.** The command
  line imported this task's helper at its start, and the helper FastAPI, so a
  packaged tool could no longer answer `--runtime-layout-json` before its
  dependencies were installed. The helper loads FastAPI when it is used now.
  Recorded with the evidence in `040`.

