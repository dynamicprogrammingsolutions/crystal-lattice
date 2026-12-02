# Crystal Lattice Bridge

The Bridge lets Crystal Lattice Control on mobile and desktop connect to
local Crystal Lattice servers across networks. Each server connects outward
to the bridge, so its local HTTP port does not need to be publicly reachable.

You can require account login, show users their own servers, and connect
without a pairing code. Six-digit pairing is also available.

## Get started

| What you want to do | Start here |
|---|---|
| Connect through an existing bridge | [Connect a server and app](docs/quickstart.md#connect-to-an-existing-bridge) |
| Deploy a bridge with account login on AWS | [EC2 deployment walkthrough](docs/ec2-bridge-deployment-walkthrough.md) |
| Run Authentik and a bridge on a Docker host | [Authentik deployment](docs/authentik-deployment.md) |
| Create, invite or approve users | [Manage bridge users](docs/authentik-users.md) |
| Try code pairing on your computer | Local example below |

The EC2 account-login walkthrough is a preview: its optional Authentik host
and complete AWS login setup have not yet been verified in a live deployment.

## Try it locally

You need a repository checkout, Docker with Compose v2, and curl.
Run from the repository root:

```bash
BRIDGE_BIND_HOST=127.0.0.1 docker compose \
  -f bridge-elixir/docker-compose.single-node.yml up --build -d --wait
curl --fail http://127.0.0.1:4000/health
```

The health response should include `"status":"healthy"`. This starts one
local bridge with code pairing and no account login.

In another terminal, use an
[installed Crystal Lattice CLI](../application/python/docs/installation.md):

```bash
crystal-lattice --server --console --enable-bridge \
  --bridge-url ws://127.0.0.1:4000/ws/websocket
```

On the same computer, create a Bridge connection in Crystal Lattice Control
using `ws://127.0.0.1:4000/ws/websocket`, select the registered server, and
enter the six-digit code printed by its terminal.
For a physical phone, follow the [local-network instructions](docs/quickstart.md#use-a-physical-device).

Stop the terminal/server with Ctrl+C and remove the local bridge with:

```bash
docker compose -f bridge-elixir/docker-compose.single-node.yml down
```

## More documentation

- [Documentation index](docs/index.md)
- [Local setup and access modes](docs/quickstart.md)
- [Advanced Docker and TLS deployment](PRODUCTION_DEPLOYMENT.md)
- [Protocol and transport reference](docs/bridge-protocol.md)
- [Development and testing](docs/development/index.md)

## License

Copyright (C) 2026 Dynamic Programming Solutions Kft.

This program is free software under the GNU Affero General Public License,
version 3 or, at your option, any later version. See the repository license
terms for details.