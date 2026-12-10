# Bridge connectivity testing strategy

## Purpose

This strategy records the decisive boundaries for transport and authenticated
bridge behavior. Focused package tests remain documented with their owning
packages.

## Test layers

| Boundary | Decisive evidence |
| --- | --- |
| Effective policy and verifier | Elixir unit tests using generated signing keys and deterministic discovery/JWKS fixtures |
| HTTP and WebSocket authorization parity | Real route/channel tests crossing join/header parsing, registry, pairing policy, resume, and proxy authorization |
| Server login and registration | Python application-plugin/credential tests plus a real Python `BridgeClient` against the bridge |
| Frontend descriptor and policy behavior | Frontend SDK unit tests plus production transport integration |
| Account isolation | One E2E with two real subjects, two registered servers, and production discovery/proxy adapters |
| Authentik compatibility | Real local Authentik login, refresh, issuer/JWKS, invitations/groups, Apple/Google fixture or real-provider checkpoints |
| Native UX | Production mobile/desktop components and native browser adapters; physical iOS/Android for hosted acceptance |
| Edge/deployment | Actual HTTPS/WSS traffic, public descriptor, no-cache/header forwarding, restart, backup/restore, and log inspection |

## Security cases

Verifier coverage includes:

- supported valid token;
- malformed compact token;
- algorithm not on the allowlist;
- unknown and rotated `kid`;
- bad signature;
- wrong issuer;
- missing/wrong audience;
- missing/empty subject;
- expired and not-yet-valid token;
- bounded clock skew;
- unavailable discovery/JWKS;
- provider response and token redaction.

Authorization coverage includes:

- unauthenticated registration/discovery/proxy rejection;
- server and frontend same subject;
- cross-subject registration/discovery/pair/resume/proxy rejection;
- pairing-required code flow;
- pairing-disabled automatic authorization without code creation;
- unsafe profile startup rejection;
- account expiry closing or rejecting long-lived access;
- account token never becoming backend `Authorization`.

## Compatibility matrix

Every implementation change retains:

- `local_open` plus pairing required;
- `static_server_token` plus pairing required;
- `oidc` plus pairing required;
- `oidc` plus pairing disabled;
- HTTP product mode;
- explicit WebSocket and hybrid diagnostics;
- direct HTTP and Bonjour application connections;
- existing valid saved pairing behavior where profile identity remains
  compatible.

## Prepared remote-host acceptance

Prepared remote-host deployment has separate coverage:
`bridge-elixir/deploy/tests/test_remote_compose.py` exercises real Git/rsync and
local filesystem state through an SSH-command adapter, with recorded Docker
and HTTP boundaries. It proves source/private-state separation, ownership
checks and no replacement after a failed build; it is not remote/network E2E.
The `integration:bridge:remote-auth` command uses a deployed public issuer and
bridge, real browser/terminal login and production SDK proxying, including a
reviewed project-only restart script. It removes only its disposable account/
invitation fixtures and does not provision infrastructure or reboot the host.
The real remote deployment and this hosted run have passed together. Native
OS callback/desktop/device UI acceptance remains separate; the test does not
claim those boundaries.

## Single-host AWS acceptance

The single-host deployment uses `integration:bridge:aws:single-host` to
provision fresh runtime/build resources and run the same real Authentik browser,
terminal device login, saved-credential CLI registration and production SDK
account-isolation checks used for hosted acceptance. All auth/client traffic
uses the generated public endpoints. A whole-instance reboot exercises both
identity persistence and relay reconnection together.

Capacity evidence records the actual one-instance topology, available host
memory, container cgroup memory peaks and zero kernel OOM kills before and
after reboot on the selected 2 GiB instance. A 2 MiB public API upload and
concurrent downloads exercise the new reverse proxy beyond its ordinary small
request path. These checkpoints are not a continuous aggregate-memory profile
or a load/capacity guarantee for larger installations. Other instance sizes
remain selectable; untested smaller sizes are not qualified by this run.

The fixture checks test-owned stack/runtime/build cleanup even when setup
fails. Existing two-host entry points keep their original defaults and can be
run with the original gated command. Native browser callback delivery and
physical device UX retain their separate manual checkpoints.

## Manual checkpoints

Automation does not replace:

- Apple and Google login through the selected hosted Authentik flow;
- global mobile login before server selection;
- desktop-triggered login making the local server authenticated;
- physical-device pairing-required and pairing-disabled UX;
- provider-owner credential setup;
- hosted deployment, relay-visibility, revocation-bound, and invitation
  acceptance.

Skipped gated tests are reported as not run unless their gate is explicitly
enabled and the scenario is collected successfully.