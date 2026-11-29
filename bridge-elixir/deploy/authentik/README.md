# Authentik-backed bridge deployment

Status: implementation profile; hosted deployment requires the Task 175 human
checkpoints.

This Compose project runs Authentik 2026.8.5 and the Crystal Bridge on one
Docker host. An external Nginx or equivalent TLS edge publishes separate
Auth and Bridge hostnames.

It deliberately does not add a Crystal account/grant service.
The embedded Authentik outpost is disabled, so the worker does not require the
Docker socket or root privileges.

## Prepare

```bash
cd bridge-elixir/deploy/authentik
cp .env.example .env
```

Replace every required secret and set the real issuer, client ID, audience,
ports, and hostnames. Keep `.env`, Authentik data, certificates, backups, and
provider credentials outside source control.

Validate without starting services:

```bash
docker compose --env-file .env.example -f compose.yml config
```

Starting, stopping, or changing a hosted deployment requires explicit approval.

Global mobile login uses the `crystal-lattice://bridge-auth/callback` URI on
iOS and Android. The blueprint also registers the earlier loopback addresses
(`localhost:1455` and `localhost:1457`, path `/auth/callback`) for build
compatibility. Register each URI as an exact match.
Terminal and desktop-delegated server login can use the device grant.

## Authentik administration checkpoint

Before client testing, configure:

The automatically loaded `blueprints/crystal-bridge.yaml` creates the public
OAuth provider/application, device and authorization-code grants, ten-minute
access tokens, `bridge-users` access policy, and invitation enrollment that
adds local invited users to that group.

The provider-owner checkpoint must still:

1. Verify that `BRIDGE_OIDC_CLIENT_ID` and `BRIDGE_OIDC_AUDIENCE` both match
   the public Authentik client ID.
2. Review the exact browser callback registrations.
3. Create an invitation through the generated enrollment flow or manually add
   a trusted social-login user to `bridge-users`.
4. Configure Apple and Google. Copy
   `blueprints/social-sources.yaml.example` to a `.yaml` file only after
   supplying its owner-controlled credentials to both Authentik services.
5. Verify that if Google is offered to iOS users, Apple is also visible in the
   Authentik-hosted source chooser.

Apple/Google credentials are intentionally absent from `.env.example`; the
social source blueprint reads them only from the Authentik server/worker
environment after the provider-owner checkpoint.

## Edge requirements

The Authentik hostname proxies to port 9000. The Bridge hostname proxies to
port 4000 and must:

- require HTTPS/WSS;
- forward WebSocket upgrades;
- forward `Authorization`, `Content-Type`,
  `X-Crystal-Bridge-Access-Token`, `X-Crystal-Bridge-Token`, and
  `X-Crystal-Bridge-Body-Present`;
- disable caching for `/bridge/v1/*`;
- redact account, pairing, transfer, and provider credentials from access
  logs.

## Backup and rollback

Back up:

- the `authentik_database` volume;
- `authentik-data/`;
- Authentik signing/certificate material;
- the private deployment `.env`.

Rollback preserves the database and data volumes and starts the previously
verified Authentik/bridge image versions. Rotating the bridge signing secret
invalidates pairing credentials. Rotating Authentik signing keys requires an
overlap window so the bridge JWKS cache can accept new tokens before old keys
are removed.

## External Authentik

Operators with an existing Authentik deployment may omit the three Authentik
services and configure the bridge with that issuer. The public descriptor and
OIDC verifier contract are unchanged.