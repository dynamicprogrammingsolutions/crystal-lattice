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
| | `python3 bridge-elixir/deploy/tests/local_sign_in_env.py status` | Shows what is reachable, and the test user's password. |
| | `python3 bridge-elixir/deploy/tests/local_sign_in_server.py stop` | Stops the server. |
| | `python3 bridge-elixir/deploy/tests/local_sign_in_env.py down` | Stops the bridge and removes the Compose project. `--keep-data` keeps the provider's database, for a faster next start. |

The addresses by default:

| What | Address |
| --- | --- |
| The provider | `http://localhost:9000` |
| The issuer | `http://localhost:9000/application/o/crystal-bridge/` |
| The bridge | `ws://localhost:4000/ws/websocket` |
| The Web application, and its sign-in return | `http://localhost:5173`, `/sign-in/callback` |
| The server of the account | `http://127.0.0.1:9500` |

When all is well, the proof ends with these steps:

```text
came back with the code and the right state
exchanged the code at http://localhost:9000
the bridge listed 1 server(s) of the account
the bridge authorized "Local sign-in test server"
a request to it went through the bridge and came back
```

To follow it by hand, pass `--headed` to the proof. To sign in from the Web
application itself, serve it on `http://localhost:5173`, the address the
provider is configured to return to.

The scripts need Docker with Compose v2, and Elixir and Erlang for the
bridge. The server and the proof also need the packages of the platform's
browser helper, `playwright` with its Chromium and `requests`; the server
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
