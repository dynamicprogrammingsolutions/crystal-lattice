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
- [Testing](testing.md)

Current public integration guidance:

- [Bridge service index](../index.md)
- [Bridge protocol guide](../bridge-protocol.md)
- [Production deployment](../../PRODUCTION_DEPLOYMENT.md)

The cross-package
[bridge-connectivity specification](../../../docs/development/specifications/bridge-connectivity/index.md)
owns portable behavior and live requirement status.

`BRIDGE_PLAN.md` is historical planning material. Use the protocol guide,
architecture and cross-package specification for current behavior.
