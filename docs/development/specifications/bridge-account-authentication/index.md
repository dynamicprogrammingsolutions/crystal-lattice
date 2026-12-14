# Bridge account authentication

How does a person sign in before selecting a server, and who keeps that login
usable? Mobile owns its account sessions. Desktop can start a login on behalf
of a connected server. That server and the terminal share the saved grant.

- [Account behavior and recovery](product-spec.md)
- [Credential ownership, callbacks and renewal](technical-spec.md)
- [Authentik integration](authentik-integration.md)
- [Requirements and evidence](requirements.md)
- [Verification](testing-strategy.md)

## Boundary with other specifications

The account session consumes the [public descriptor](../bridge-connectivity/protocol.md#public-authentication-descriptor)
and supplies a current access token for the selected profile. The
[connectivity contract](../bridge-connectivity/authentication.md) controls
verification, discovery, pairing and request authorization. A global account
can exist with no bridge selected and no active server connection.

[Administration](../../../../bridge-admin/docs/development/specifications/administration/index.md) owns invitations, membership and administrator
sessions. [Deployment](../../../../bridge-elixir/docs/development/specifications/bridge-deployment/index.md) provisions the issuer, secrets and
public origins. [Frontend lifecycle](../frontend-connection-lifecycle/index.md)
owns connection attempts and repair. No server login gives a client the
server's refresh credential.
