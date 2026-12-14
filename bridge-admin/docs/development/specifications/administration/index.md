# Hosted bridge administration

**Not implemented.** The portal is the first delivery for operators. A local
administration command is independent of this target. The owner can invite a
person using an email address, review verified applications and manage access
without opening the Authentik administrator interface.

- [Operator and applicant experience](product-spec.md)
- [Portal, administrator authorization and Authentik workflows](technical-spec.md)
- [Requirements and evidence](requirements.md)
- [Hosted acceptance](testing-strategy.md)

## Ownership

This service owns the administrator's session, admission decisions, enrollment
experience, completion pages, and which email is sent to whom. Authentik owns
identity, groups and actual mail delivery. The portal's confidential client
and restricted administrator role are separate from regular bridge login.

- [Deployment](../../../../../bridge-elixir/docs/development/specifications/bridge-deployment/technical-spec.md#hosted-portal-and-authentik-email) owns containers, HTTPS origins, secrets and SMTP settings.
- [Bridge account authentication](../../../../../docs/development/specifications/bridge-account-authentication/index.md) owns sign-in for Control and registered servers.
- [Connectivity](../../../../../docs/development/specifications/bridge-connectivity/index.md) owns how the bridge enforces a valid grant.

The portal is outside the path of a proxied request. A portal outage must not
prevent an existing user from signing in or reaching their server.
