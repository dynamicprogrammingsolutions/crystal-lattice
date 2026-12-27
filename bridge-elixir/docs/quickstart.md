# Bridge service quickstart

Use an existing bridge to connect your server and apps, or run the local
example below. For hosted account login, follow the
[EC2 bridge installation guide](ec2-single-host.md) or
[Authentik deployment guide](authentik-deployment.md).

## Connect to an existing bridge

You need the bridge URL from its operator, an
[installed Crystal Lattice CLI](../../application/python/docs/installation.md),
and Crystal Lattice Control on desktop or mobile.

For a bridge with account login:

1. Set `application.bridge_url` in your
   [server configuration](../../application/python/docs/configuration.md)
   to the bridge URL, such as `wss://bridge.example.com/ws/websocket`.
   If `.crystal/profile.json` already has `bridge_url`, update that value too;
   the project profile takes precedence.
2. Log in using `crystal-lattice auth login bridge`.
3. Run `crystal-lattice --server --console --enable-bridge` and keep it open.
4. On mobile, add the same bridge and choose **Log in** on its entry. You
   can also use the Home account menu before selecting a server if the bridge
   shares your [main sign-in settings](../../mobile/crystal-lattice-control-rn/docs/bridge-account-login.md).
   Desktop can initiate sign-in for a directly connected local server.
5. Select your registered server. If the bridge requires code pairing, enter
   the code printed by the server; otherwise it connects without a code.

Use the same account on the server and app. Only that account's connected
servers appear. If the list is empty, check `crystal-lattice auth status bridge`
in the server's project directory and look for **Registered server with bridge**
in its terminal. A phone login alone does not register a server.

The phone stores its account grant in platform secure storage. The server
stores its own grant under the active configuration directory in
`auth/bridge-oauth.json` by default. Workspaces using the same configuration
share that grant. Desktop sends the browser result to the connected server,
which performs the token exchange. Keep the grant file and terminal output
private. The terminal displays pairing codes when required.

Use a trusted operator. HTTPS and WSS encrypt each network connection to the
bridge. The relay can read request and response data, including application
credentials. There is no end-to-end encryption between the app and server.

If the server prints **Bridge sign-in required**, leave it running. In another
terminal, open the same project directory and run `crystal-lattice auth login
bridge` with the same configuration. Alternatively, connect Desktop directly
to that server and choose **Log in to bridge** in the Sessions header or the
**Bridge sign-in required** banner. Finish in the system browser with the
Desktop login status window open. The server saves the new login and
prints **Bridge reconnected**. For **Identity provider temporarily unavailable**
or **Bridge connection unavailable**, the server retries automatically. If
it reports that the bridge rejected a renewed login, check the bridge's issuer,
client ID and audience with its operator.

For a bridge using only code pairing, start the server with its URL:

```bash
crystal-lattice --server --console --enable-bridge \
  --bridge-url wss://bridge.example.com/ws/websocket
```

If the operator requires a static registration token, configure it privately
as `application.bridge.server_token` before starting the server.
In Control, choose **Home → New connection → Bridge**, add the bridge URL,
select the server and enter the six-digit code printed by its terminal.

## Choose an access mode

| Mode | Use it for | How users connect |
|---|---|---|
| `local_open` | Local development | Any server may register; apps must pair with a code |
| `static_server_token` | Code pairing without user accounts | The server needs an operator-issued token; apps pair with a code |
| `oidc` | Accounts and invitations through Authentik or another OIDC provider | Servers and apps log in; code pairing can be required or disabled |

The local single-node and cluster examples below use `local_open`. For
account login, use the Authentik profile or authenticated AWS deployment
settings. See the [access-profile configuration](../PRODUCTION_DEPLOYMENT.md#authentication-and-pairing-profiles).
Changing shell variables alone does not add authentication settings to a
Compose file that does not pass them to its services.

## Run one bridge with Docker

You need Docker with Compose v2 and curl. From the repository root:

```bash
BRIDGE_BIND_HOST=127.0.0.1 docker compose \
  -f bridge-elixir/docker-compose.single-node.yml up --build -d --wait
curl --fail http://127.0.0.1:4000/health
```

The response should include `"status":"healthy"`. The bridge URL for apps
and servers on this computer is `ws://127.0.0.1:4000/ws/websocket`.
Follow the code-pairing instructions above with that URL.

Stop the terminal/server with Ctrl+C, then remove the bridge with:

```bash
docker compose -f bridge-elixir/docker-compose.single-node.yml down
```

For native Elixir development, see [Development](development/index.md).

## Use a physical device

A phone cannot reach your computer through `127.0.0.1`. For the local
code-pairing example, use an app build that permits local HTTP and expose
the bridge on your trusted local network. For a regular mobile installation,
use an HTTPS bridge deployment.

```bash
BRIDGE_BIND_HOST=0.0.0.0 docker compose \
  -f bridge-elixir/docker-compose.single-node.yml up -d --wait
```

Use your computer's reachable LAN address in the phone's bridge URL, for
example `ws://192.168.1.10:4000/ws/websocket`. Keep the phone on the same
network and allow the port through your computer's firewall.
Account login requires an HTTPS issuer trusted by both the app and server;
the [hosted deployment](ec2-single-host.md) provides public
HTTPS endpoints.

## Keep a stable server identity

Use `--bridge-server-id` or the normal project profile to keep the same
server identity across restarts. A saved pairing credential can reconnect
while it remains valid and the bridge retains its signing secret. In account
mode, the app must also have valid login credentials for the same account.

Use `--bridge-http-base` only when the public HTTP origin cannot be derived
from the WebSocket URL.

## Run a local two-node cluster

From the repository root:

```bash
docker compose -f bridge-elixir/docker-compose.yml up --build -d --wait
curl --fail http://127.0.0.1:4000/health
```

This starts two bridge nodes behind HAProxy. The app uses the same public
bridge URL, `ws://127.0.0.1:4000/ws/websocket`.
Stop the cluster with:

```bash
docker compose -f bridge-elixir/docker-compose.yml down
```

The supplied cluster is for local development. Hosted deployment requires
HTTPS/WSS and deployment-specific secrets; see
[Docker and TLS deployment](../PRODUCTION_DEPLOYMENT.md).

For transport diagnostics and test commands, see the
[protocol reference](bridge-protocol.md#transport-modes) and
[testing guide](development/testing.md).
