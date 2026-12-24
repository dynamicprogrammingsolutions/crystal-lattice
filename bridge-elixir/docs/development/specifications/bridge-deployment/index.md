# Bridge deployment and operations

The deployment package supplies reproducible ways to run and update a bridge,
with optional managed identity infrastructure. This specification owns topology,
configuration, secrets, edge behavior, maintenance and recovery. Start with the
[installation guides](../../../index.md) for available commands.

- [Deployment design and configuration](technical-spec.md)
- [Requirements and evidence](requirements.md)
- [Deployment acceptance](testing-strategy.md)

| Operator goal | Topology and scope |
| --- | --- |
| Try the bridge or test cross-node routing | Single-node or clustered Docker Compose behind a test edge |
| Update a prepared Docker host | Sync committed source and redeploy the selected service, preserving private settings and identity data |
| Run on one EC2 instance | Managed Authentik, PostgreSQL and bridge with separate HTTPS origins |
| Separate identity and relay | Dedicated EC2 deployments or a separately managed public issuer |
| Deploy the relay with other services | Combined EC2 deployment with the orchestrator, or public and secure Fargate variants |
| Host the administration portal | Proposed additional web container, independent public address and Authentik SMTP settings. Not implemented. |

## Related contracts

The [connectivity specification](../../../../../docs/development/specifications/bridge-connectivity/index.md) defines the protocol and what
must survive proxying and node changes. [Account authentication](../../../../../docs/development/specifications/bridge-account-authentication/index.md)
defines login behavior. [Administration](../../../../../bridge-admin/docs/development/specifications/administration/index.md) defines enrollment,
review and mail triggers. Those services have independent acceptance criteria.
Operating the bridge alone does not require the portal.
