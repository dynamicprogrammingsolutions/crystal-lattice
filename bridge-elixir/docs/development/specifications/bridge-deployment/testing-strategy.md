# Bridge deployment acceptance

Verify the public boundary of each topology. Confirm TLS, WebSocket upgrade,
HTTP/2 where promised, uncached responses, forwarding and redaction. Pair a
real server and client and exercise a proxied request across restart. Use the
[connectivity matrix](../../../../../docs/development/specifications/bridge-connectivity/testing-strategy.md#compatibility-matrix)
and [account checks](../../../../../docs/development/specifications/bridge-account-authentication/testing-strategy.md) for the actual client
behavior. Keep automation, isolated fixtures and physical acceptance distinct.

- Cover single-node Compose, a cluster without affinity, and managed Authentik
  with each supported pairing policy.
- Check the separate EC2 and combined EC2 paths independently. Exercise both
  image builds and the protected orchestrator endpoint on the combined host.
- Exercise the applicable public Fargate cases and both secure Fargate domain
  options. Verify a new network and discovery namespace on origin replacement
  and repeat login and SDK proxying after stop/start.
- Retain public HTTPS/WSS, relay visibility, revocation-bound, signing-key
  rotation and isolated restore checks. A successful restart does not prove a
  backup can restore identity. Verify test resource cleanup after failures.

## Credential expiry and key replacement

From the repository root, run the disposable test with Docker Compose,
Playwright Chromium and the CLI environment available.

```bash
.venv/bin/python test/fixture/bridge-auth/authorization.py
```

It exercises public discovery, real PKCE grants, replacement and rollback
through Authentik, rejection of revoked renewal, expiry of live server and
app channels, registration cleanup and log redaction. Its 30-second tokens
and zero skew apply only to that deployment. From `bridge-elixir`, run
`mix test test/bridge/oidc_discovery_integration_test.exs` for an issuer
that publishes both signing keys during rotation.

## Prepared remote-host acceptance

Prepared remote-host deployment has separate coverage:
`bridge-elixir/deploy/tests/test_remote_compose.py` exercises real Git/rsync and
local filesystem state through an SSH-command adapter, with recorded Docker
and HTTP boundaries. It proves source/private-state separation, ownership
checks and no replacement after a failed build. It also checks that the bridge
sync preserves watched files, the Authentik target backs up the two managed
files once, and unsafe targets, missing mounts, unrecognized edits, worker
failures and issuer mismatches fail the operation. For a real Compose upgrade,
start with the previous sign-in files, run the Authentik command twice, verify
the worker's applied hashes and one backup, compare all container IDs and
start times, then complete a browser login. A local SSH adapter leaves the
network SSH boundary untested.
The `integration:bridge:remote-auth` command uses a deployed public issuer and
bridge, real browser/terminal login and production SDK proxying, including a
reviewed project-only restart script. It removes only its disposable account/
invitation fixtures and does not provision infrastructure or reboot the host.
The isolated SSH run used a prepared host with 4 GiB RAM and 4 GiB swap.
It ran `npm run deploy:bridge` twice and `npm run deploy:authentik` once
before the hosted test. It checked the identity container IDs and private
configuration digests after each action and after the bridge restart. Native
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

## Identity assets and portal

Both AWS identity source archives must contain `user_settings.py`, the
account-switch blueprint and all logo variants. The local recording-AWS lifecycle test checks the actual
uploaded archive members. Compose consumers and the real browser fixture verify
that the blueprint and mounted media operate on the pinned Authentik version.

The [portal acceptance test](../../../../../bridge-admin/docs/development/specifications/administration/testing-strategy.md) includes
mail capture, verification, enrollment and approval. Measure the additional
service on the selected host and prove restricted credentials, restart and
rollback before extending capacity claims to a five-service deployment.

Verify both deployment paths at the shared address. Check the identity root
redirect separately from discovery, recovery and browser callbacks. Confirm
`/health` still succeeds while the portal is stopped and `/api/public` fails.
Run the signed-in browser through the production HTTP SDK and a credentialed
fetch. The registered Python server must receive application authorization
without cookies. Its response must leave the portal session unchanged and
active documents must arrive as inert data. Include rollback to a compatible
previous portal while the protected relay stays available.

### Five-service capacity and isolation

A disposable single-host run in `eu-west-1` used an x86_64 `t3.small`, two
vCPUs, 1,909 MiB visible memory and a temporary 2 GiB swap file. The base
installer does not configure swap. Both samples included the private test
relay. CodeBuild built the images away from the runtime. Three browser logins
ran alongside the Python/SDK test with a 2 MiB upload and eight concurrent
verified downloads. With the portal running, six simultaneous authenticated
directory requests added load. The sampler took one reading per second.

| Observation | Portal stopped | Portal running with burst |
|---|---:|---:|
| Samples | 51 | 64 |
| Minimum available RAM | 416 MiB | 153 MiB |
| Final available RAM | 432 MiB | 304 MiB |
| Full memory pressure stalls | 0.14 s | 2.34 s |
| Maximum swap in use | 0 MiB | 30.5 MiB |
| Portal working set before / maximum / after | — | 121 / 175 / 141 MiB |
| Portal anonymous memory before / maximum / after | — | 78 / 135 / 103 MiB |
| Whole SDK test duration | 11.32 s | 12.28 s |
| Slowest of three sign-ins | 12.10 s | 17.65 s |

All six requests succeeded in 9.50–10.25 seconds. There were no OOM kills
or container restarts during the samples. The small sample, cold caches and
simultaneous workloads limit interpretation. These timings include browser
and SDK setup and do not establish a sustained throughput or concurrency
limit. The SSH qualification used the same host and a fresh project.

Two subsequent fresh CloudFormation runs reached 175 and 161 MiB minimum
available memory. Each burst completed all six directory reads. The slowest
requests took 12.19 and 11.97 seconds. The latter run observed a 175 MiB
portal cgroup peak and no OOM kills or restarts. Allow extra headroom for
shared workloads and schedule identity changes away from active sign-ins.


Exercise the production image on the selected deployment paths. Verify that
Phoenix serves the matching assets and API, then update and roll back the
portal while the bridge continues serving requests.

Compare the four-service baseline with the same host and workload after
adding the portal. Record CPU and memory limits, architecture, swap settings,
concurrency, request mix and sample interval. Exercise idle and warmed-up
states, simultaneous administrator operations and a burst followed by recovery.
Measure memory while requests wait, during response generation and after they
finish. Record anonymous memory, container peaks, active working set, swap
traffic, memory pressure stalls, OOM events and restarts. Measure build peaks
separately if building on the host.

Run representative bridge transfers and Authentik logins concurrently. Compare
throughput, errors and tail latency against the baseline. Verify an existing
connection and normal login with the portal stopped. Report both the host's
headroom and the impact on other services. An idle sample or a synthetic
framework benchmark alone cannot qualify the deployment.
