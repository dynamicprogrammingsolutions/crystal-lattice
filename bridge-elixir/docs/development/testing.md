# Bridge service testing

## Test ownership

Use the smallest boundary that can observe the behavior:

| Boundary | Owns |
| --- | --- |
| Elixir unit/route tests | Registries, pairing/session state, channel routing, credentials, transfer state, limits, cleanup, compression/edge configuration |
| Python adapter tests | Legacy/v2 local forwarding, raw bytes, headers, task tracking, cancellation |
| Frontend SDK unit tests | Mode factory, URL derivation, exact routing, parsing, timeouts, no fallback |
| SDK bridge E2E | Real SDK → Elixir → Python → FastAPI behavior |
| Two-node bridge E2E | No-affinity registration, pairing, and raw transfer |
| Hosted edge E2E | TLS edge, real WebSocket/HTTP forwarding, gzip, HTTP/2 configuration |
| Native mobile tests | Mode selection, saved/default behavior, and rollback |
| Local sign-in environment | The sign-in flow as a user meets it, on one machine: the provider, the bridge, a server of the account, and a browser |

Do not duplicate the full large-payload matrix in Elixir, Python, SDK, and
mobile tests. State-machine failure cases belong in focused tests; one
production-adapter E2E proves the assembled path.

## Elixir suite

```bash
cd bridge-elixir
mix test
```

The suite covers:

- server registration, replication messages, takeover, rejection, and PID
  cleanup;
- pairing code shape, success, invalid attempts, cancellation, and signed
  credential validation;
- legacy session/resume and concurrent full/chunked request handling;
- HTTP v1 capability, pairing, raw request/response, transfer credentials,
  timeout, and response byte limit;
- CloudFront and HAProxy edge settings.

## Two-node integration

Use an activated Python virtual environment. From the repository root:

```bash
cd bridge-elixir
docker compose up --build -d --wait
python3 -m pip install -r requirements.txt
BRIDGE_URL=ws://localhost:4000/ws/websocket python3 test_docker.py
BRIDGE_URL=ws://localhost:4000/ws/websocket \
BRIDGE_HTTP_BASE_URL=http://localhost:4000 python3 test_http_cluster.py
```

These commands start the Docker/HAProxy cluster, then run:

- legacy server registration, cluster-visible discovery, pairing, and resume;
- HTTP pairing through HAProxy;
- a 1.2 MB raw request and 900 KB raw response;
- HAProxy log assertions proving that one transfer's proxy, request download,
  and response upload span both bridge nodes.

Stop it with `docker compose down`. The existing Makefile and
`run-integration-tests.sh` convenience runner use the legacy `docker-compose`
executable; the commands above use the Compose v2 plugin directly.

## Frontend SDK E2E

From the repository root:

```bash
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge
```

Docker mode covers five production-adapter cases:

- legacy large request/response;
- HTTP-only large JSON, raw binary, gzip, token resume, and events;
- hybrid normal HTTP plus event-only WebSocket routing;
- bridge restart/recovery;
- legacy concurrent slow/fast requests.

`integration:bridge:aws:auth` provisions a fresh standalone EC2 bridge and
Authentik. It runs Chromium and CLI logins through the public endpoints,
checks owner-only SDK requests across an EC2 reboot, and verifies cleanup.
For prerequisites and commands see the [SDK integration guide](../../../packages/frontend-sdk/src/integration/__tests__/README.md).

For a remote single-node deployment:

```bash
BRIDGE_E2E_MODE=external \
BRIDGE_E2E_URL=wss://bridge.example.com/ws/websocket \
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge
```

External mode leaves the deployment running and intentionally skips the
self-managed bridge-restart case. It still covers legacy large payloads,
HTTP-only raw and JSON bodies, gzip, resume, event polling, hybrid routing,
and concurrent legacy requests.

## Local sign-in environment

The sign-in flow as a user meets it, on one machine and with no domain: the
real identity provider with its login page, the bridge in sign-in mode, a
server of the account, and a browser. Everything is on `localhost` with a
port, and every address and secret is a setting in
`<repository>/.crystal/local-sign-in/env`. The scripts write that file on
first use, with throwaway values; it is private and ignored.

The provider runs in Docker, under the Compose project
`crystal-lattice-local-sign-in`, from `deploy/authentik/compose.yml`; its
blueprints create the application, the public client, the `bridge-users`
group, and the login flow. **The bridge runs on the host.** It fetches the
provider's published settings at the issuer's address and insists that they
name the same issuer, and inside a container `localhost` is the container
itself.

| Step | Command | What it does |
| --- | --- | --- |
| 1 | `python3 bridge-elixir/deploy/tests/local_sign_in_env.py up` | Starts the provider, waits for its blueprints, creates the test user in `bridge-users`, compiles the bridge's dependencies when needed, and starts the bridge. |
| 2 | `python3 bridge-elixir/deploy/tests/local_sign_in_server.py start` | Starts a server of this repository in a scratch workspace, with the bridge-auth plugin and nothing else, and logs it in as the test user through the plugin's device login, approved in a headless browser. |
| 3 | `python3 bridge-elixir/deploy/tests/local_sign_in_proof.py` | In a browser: the provider's login page, the return to the Web application's address, and, from that page, the exchange of the code, the list of the account's servers, and a request to the first of them through the bridge. |
| 4 | `npm run dev --prefix web/crystal-lattice-web`, then `python3 bridge-elixir/deploy/tests/local_sign_in_web_app.py` | The Web application itself, in a browser: it opens the provider's sign-in, comes back, finishes the sign-in, lists the servers, connects to one through the bridge, reads its sessions, creates one, and keeps the sign-in over a reload. |
| | `python3 bridge-elixir/deploy/tests/local_sign_in_env.py status` | Shows what is reachable, and the test user's password. |
| | `python3 bridge-elixir/deploy/tests/local_sign_in_server.py stop` | Stops the server. |
| | `python3 bridge-elixir/deploy/tests/local_sign_in_env.py down` | Stops the bridge and removes the Compose project. `--keep-data` keeps the provider's database, for a faster next start. |

The addresses by default:

| What | Address |
| --- | --- |
| The provider | `http://localhost:9000` |
| The issuer | `http://localhost:9000/application/o/crystal-bridge/` |
| The bridge | `ws://localhost:4000/ws/websocket` |
| The Web application, and its sign-in return | `http://localhost:5173`, `/sign-in` (one level deep: the built page's relative assets resolve there) |
| The server of the account | `http://127.0.0.1:9500` |

When all is well, the proof ends with these steps:

```text
came back with the code and the right state
exchanged the code at http://localhost:9000
the bridge listed 1 server(s) of the account
the bridge authorized "Local sign-in test server"
a request to it went through the bridge and came back
```

To follow either by hand, pass `--headed`. The Web application's page is
served on `http://localhost:5173`, the address the provider is configured to
return to.

All of it in one command, as a suite that starts and stops everything:
`npm run integration:bridge:web-sign-in` in `packages/frontend-sdk`. It
builds the Web app for the environment's bridge and serves the build
statically, as a published app is served, and runs the steps below.

When the Web application itself is driven, the run ends with these steps:

```text
1. The page opened. The account is signed out.
2. The page opened the provider's sign-in
3. Signed in at the provider as local-sign-in.
4. The provider came back to the page, which finished the sign-in.
5. Signed in as “…”. The address bar is http://localhost:5173/; a credential is kept (1), nothing is under way (0).
6. The page lists 1 server(s) of the account: Local sign-in test server.
7. Connected through the bridge to “Local sign-in test server”; the page shows it as connected.
8. The server answered through the bridge: its sessions were read (0 listed).
9. A session was created from the page through the bridge (0 listed before, 1 after).
10. After a reload the page is still signed in, with the servers, and no new sign-in.
```

A sign-in kept by an earlier run is used as it is. The run proves the page's
reads through the bridge, and a write: the bridge's preflight admits the
`Idempotency-Key` header the SDK sends with its writes, which it has done
since 2026-12-24 (`test/bridge/http_router_test.exs` keeps it so).

When the desktop application is driven (`--shell electron`, or `--shell both`
for the page and then the application), the same environment serves it, and
the run ends with these steps:

```text
1. The application opened, and the account is signed out.
2. The sign-in was seen through to the account “Local sign-in test user”.
3. The account's servers are listed: 1.
4. Connected through the bridge; the server answered with its sessions.
5. Signed out: the servers went, and the connection ended.
```

The application opens the sign-in page in the system browser, which the
tests must not open: `local_sign_in_opener.py` opens it instead, in a
scripted browser, signs in there as the test user, and comes back to the
application's loopback port, as the system browser would. Everything else is
the application's own: the sign-in it builds, the port it listens on, the
sealed store it keeps the account in, and the channel its page's requests
take.

The VS Code extension is not driven by this environment: its sign-in returns
to `vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in`, which the
operating system hands to the running editor. Its host side is tested with
the return given as the editor would give it
(`vscode/crystal-lattice-vscode/test/unit/bridgeAccount.test.ts`), and the
dispatch itself is shown by a sign-in by hand.

The scripts need Docker with Compose v2, and Elixir and Erlang for the
bridge. The server, the proof, and the Web application's run also need the packages
of the platform's browser helper, `playwright` with its Chromium and `requests`; the server
itself runs with the interpreter of the repository's `.venv`, whichever
interpreter runs the script.

Things to know:

- The provider asks a user to confirm the first sign-in to an application,
  and remembers it. A later sign-in goes straight back.
- The provider's session counts for every port of `localhost`, so a browser
  that is already signed in skips the login page. That is single sign-on.
- A full `down` discards the provider's database, and with it the account and
  the server's saved login. `start` checks a saved login against the provider
  and signs in again when it no longer holds.
- Other containers on the machine are not touched. The project has its own
  name, its ports are bound to loopback, and `down` removes only its own
  containers and volume.
- The environment runs this repository's bridge. It does not stand in for a
  deployment; for those, use the hosted suites above.

## Focused package suites

```bash
pytest application/python/tests/test_bridge_client_chunked_http.py \
  application/python/tests/test_bridge_client_local_request.py \
  application/python/tests/test_bridge_client_http_transfer.py -q

npm --workspace @crystal-lattice/frontend-sdk test

npm --workspace crystal-lattice-control-rn test
```

Use the mobile package's Detox bridge-transport scripts for both supported
simulators when bridge connection UI or persistence changes.

## Focused safety coverage

The coverage combines broad E2E evidence with deterministic state tests
that E2E cannot reliably inspect:

- atomic active-transfer saturation;
- request byte limits;
- frontend/server/request-consumer/response-uploader loss;
- complete token/server/direction/expiry mismatch cases;
- Python cancellation during each I/O phase and task-map cleanup;
- complete saved mobile mode/token reconstruction.
