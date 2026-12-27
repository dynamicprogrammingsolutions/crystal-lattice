# Bridge service development

For an Elixir/Erlang development environment, the project declares
Elixir `~> 1.14` in `mix.exs`. Run from `bridge-elixir`:

```bash
mix deps.get
BRIDGE_CLUSTER_STRATEGY=none mix run --no-halt
```

Keep that process running and check `http://127.0.0.1:4000/health` from
another terminal. Docker-based setup is in the
[local quickstart](../quickstart.md).

- [Architecture](architecture.md)
- [Bridge deployment and operations specification](specifications/bridge-deployment/index.md)
- [Account authentication specification](../../../docs/development/specifications/bridge-account-authentication/index.md)
- [Hosted administration target](../../../bridge-admin/docs/development/specifications/administration/index.md)
- [Testing](testing.md)

Current public integration guidance:

- [Bridge service index](../index.md)
- [Bridge protocol guide](../bridge-protocol.md)
- [Production deployment](../../PRODUCTION_DEPLOYMENT.md)

The cross-package
[bridge-connectivity specification](../../../docs/development/specifications/bridge-connectivity/index.md)
owns transport, protocol authorization and their verification status.

`BRIDGE_PLAN.md` is historical planning material. Use the protocol guide,
architecture and cross-package specification for current behavior.
