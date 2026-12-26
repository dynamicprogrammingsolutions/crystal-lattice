# Frontend Sdk

Frontend Sdk package for Crystal Lattice.

## Testing

Run fast/default package tests from the repository root:

```bash
npm --workspace @crystal-lattice/frontend-sdk test
```

Or from this package directory:

```bash
npm test
```

The default Vitest config excludes `src/integration/**`, so this command is the
safe everyday check for SDK logic, transports, reducers, plugin helpers, and
other unit-style tests.

Development documentation starts at
[docs/development/index.md](docs/development/index.md).

Integration and e2e suites live under `src/integration/__tests__` and are
selected by explicit package scripts. Start with the detailed integration guide:

- [src/integration/__tests__/README.md](src/integration/__tests__/README.md)

Common categories:

- Local backend integration: `npm run integration:backend`
- Hosted provider integration: `npm run integration:backend:openai`, `npm run integration:backend:openrouter`, `npm run integration:backend:openrouter-images`, `npm run integration:backend:openrouter:mcp`
- Bridge e2e: `npm run integration:bridge`
- Cloud orchestrator e2e: `npm run integration:cloud`, `npm run integration:cloud:profiles`
- AWS-backed e2e and maintenance commands: run only when intentionally working on those deployments

## Bridge transport modes

`createBridgeConnectionTransport()` supports WebSocket, HTTP, and hybrid
operation. HTTP is the product default; explicit WebSocket and hybrid modes
remain available for development diagnostics and never provide automatic fallback.

See [Bridge transports](docs/bridge-transports.md) for pairing, mode routing,
binary behavior, persistence, lifecycle, and rollback.

## Bridge account sign-in

`BridgeLoginManager` signs in to a bridge's account with OIDC and PKCE, keeps
the tokens, refreshes them, and reports the account's status. It is the same
code for every frontend; a host supplies what is its own:

| The host supplies | For |
| --- | --- |
| `credentials` | where the tokens are kept: protected storage, or the browser's local storage |
| `attempts` | where a sign-in under way is kept until the provider returns |
| `redirect` | how the sign-in page opens, and how the return is received when a receiver can wait |
| `fetchImpl`, `now`, `pkce` | as they are on the host |
| the return address | `beginLogin`: the address registered with the provider for this host |

A sign-in has two steps, because a browser navigates away: `beginLogin(profile,
{ redirectUri })` builds the request and returns the address to open;
`completeLogin(profile, returnedAddress)` checks the return, exchanges the
code, and keeps the credential. A host whose receiver waits calls
`login(profile, { redirectUri })`, which does both. `getAccessToken(bridgeUrl)`
gives a token for `HttpBridgeTransport`, refreshing it near expiry.
`accountStatus` says `signed_out`, `signed_in`, or `unavailable`.
`openAuthorization(request)` opens the sign-in page of a request.

How the person chooses an account differs by host, so it is injected too:
`accountSwitch` is given the authorization address when no account signed in
before. The default asks the provider's own account API, as the mobile app
does; a page cannot, that API answering no page from another origin, and
supplies its own.

Addresses of the provider must be `https`, except plain `http` on loopback for
an environment on the same machine.

`createBridgeAccount` is the account over the core: a state that views
subscribe to (`signed_out`, `signed_in`, `unavailable`, or not yet known; the
servers; whether it is busy; an error in words), with `check`, `signIn`,
`signOut`, `authorize`, and `accessToken`. `describeAccountError` turns the
core's codes into sentences.

`createHostBridgeService` is for the side that performs the requests: an
application process or an extension host that owns the sign-in, the
credentials, and the bridge's transport, where the page holds none of them.
The host supplies its credential store, and a redirect that opens the sign-in
page and waits for the return (a loopback port, or the application's own
scheme). The sign-in is then seen through in one call. `openPage()` gives each
page the requests of the server the account last let it reach, for a
`MessageRequestHandler` to perform under the bridge's address; a sign-out ends
them. A page shows the account through a mirror of its state and asks the host
for what it wants done (`createRemoteBridgeAccount` of the Web UI package);
the tokens never reach it.

Those asks are one contract, shared by the desktop application and the VS Code
extension (`bridgeAuth/bridgeCalls.ts`): four kinds, `bridge.state`,
`bridge.signIn`, `bridge.signOut`, and `bridge.authorize` with a server's id.
`readBridgeCall` reads one from a message and refuses anything else;
`answerBridgeCall` answers it for one page over the host service.

## Message transport

`MessageTransport` serves a frontend that cannot reach the network itself,
such as the renderer of a desktop shell. The backend logic stays on that side;
only the request crosses a channel to the side that performs it.

The host supplies two functions: `send` carries a message to the performing
side, and `onReply` delivers replies back. A request message carries an id, the
server to call, and the request's fields, including the timeout resolved by the
shared rules; the reply carries the same id and either the response or the
error. A request that aborts or times out sends a cancel message, so the
performing side can stop it.

The other side is `MessageRequestHandler`. It reads and checks each message
that arrives, because the page is not trusted, and performs the request with
`FetchTransport`. Every address passes through `parseHttpUrl`, which admits
plain `http` and `https` addresses only. A transport may be named for one
address (`transports: [{ baseUrl, transport }]`): requests to that address go
through it, as a bridge's do through the transport that carries what they
need; every other address goes over `fetch`.

The Electron desktop shell uses both: `desktop/crystal-lattice-desktop-electron`.

## Session request status

The optional backend and saved-connection status query contracts are described
in [Session request status](docs/session-request-status.md).

## Agent descriptors

Stable agent IDs and optional ordered title/description metadata are described
in [Agent descriptors](docs/agent-descriptors.md).

## Session and message projection

The REST backend can retrieve plugin-filtered session summaries and projected
canonical message ranges without changing the complete list methods. See
[Session and message data queries](docs/session-data-query.md).

## License

Copyright 2026 Dynamic Programming Solutions Kft.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

<http://www.apache.org/licenses/LICENSE-2.0>

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
