# Server cross-origin access

Make the local server answer browser cross-origin requests from the origins
it is told to trust, and from no others, so that a Web app served from another
origin can connect to it directly. Off by default.

Taken over from `040-web-connections-and-delivery.md` (2026-12-20), which held
the server's part in its third requirement and keeps what the browser does.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Feeds: tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md

## Requirements checklist

- [ ] R1. Off by default. Without the setting, the server answers
  cross-origin requests as it does today: it sends no CORS headers.
- [ ] R2. Explicit origins. The server is told which origins to trust (local
  addresses and the Web app's subdomain among them, as the user decides per
  installation), and it answers the preflight and sends
  `access-control-allow-origin` only for those; any other origin is refused
  as today.
- [ ] R3. Only what the client uses. The methods and the request headers are
  limited to those of the shared SDK's API; cookies are not admitted.
- [ ] R4. A wildcard only when asked for by name, and then the server says so
  when it starts: a page on an allowed origin can send prompts, and prompts
  can run tools.
- [ ] R5. Proven and described: a test of the setting, tests of the server
  with an allowed and a refused origin, and the server's documentation.
- [ ] R6. Ready for `--web`. The server's flag that serves the Web app from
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

- [ ] Read how a command-line option reaches the application today (the
  `--host` and `--port` path), and list the methods and headers the SDK's
  transport sends.
- [ ] Add the setting (the flag, the variable, their precedence, the check
  of each entry, the warning for the wildcard) with unit tests.
- [ ] Add the middleware behind the setting, the function that computes the
  trusted origins, and the line at startup that names them.
- [ ] Test the application through its HTTP surface: an allowed origin (the
  preflight and a request), a refused origin, and no setting; one of them
  against a server started on a port.
- [ ] Document the setting where the server's command line is described, and
  in the Web shell's README (a built page needs it, a proxied one does not).
- [ ] Run the application suite, the new integration test with its marker,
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

- [ ] Setting added, with unit tests
- [ ] Middleware, the computing function, and the startup line added
- [ ] Tests through the HTTP surface pass (allowed, refused, none)
- [ ] Integration test against a started server passes, with its marker
- [ ] Documentation updated
- [ ] Suite, lint, format, and type-check pass

### Requirement verification

| Requirement | Evidence |
|---|---|
| R1, off by default | The HTTP-surface test with no setting: no `access-control-*` header on a request with an `origin` header |
| R2, explicit origins | The HTTP-surface tests: the preflight is answered and the header is sent for a listed origin; neither for another |
| R3, methods and headers | The unit test of the middleware's configuration: the exact lists, no credentials; the preflight of a method outside the list is refused |
| R4, wildcard | The unit test of the setting: `*` is read only as such; the startup line is checked in the test of a started server |
| R5, proven and described | The tests above; the documentation steps ticked |
| R6, ready for `--web` | The unit test of the function that computes the trusted origins, with an origin given the way `--web` will give it |
