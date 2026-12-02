# Deploy an authenticated bridge on EC2

Deploy a new Crystal Lattice bridge on AWS, create a user in Authentik, and
connect your local server and apps with that account. The default setup
connects your own servers without a six-digit pairing code.

**Preview:** The optional Authentik EC2 host and the complete AWS account-login
setup have not yet been verified in a live deployment.

## What you need

- A Git checkout of the revision you want to deploy. Image builds use its
  committed sources. Run the commands below from the repository root in Bash.
- AWS CLI credentials for the intended account, Python 3, OpenSSL and curl.
  The AWS permissions and cost categories are listed in the
  [standalone EC2 guide](../deploy/aws-ec2/README.md).
- An installed Crystal Lattice terminal/server with the bridge-auth plugin,
  and a desktop/mobile build for the connection checks.
- For a new Authentik installation: the optional CloudFormation identity-host
  helper below, or your own Docker Compose v2 host with public HTTPS.
- A unique stack name and a chosen AWS region.

The new AWS setup creates two EC2 hosts: one for Authentik and PostgreSQL,
and one for the bridge. Each has a generated CloudFront HTTPS endpoint.
No custom domain or local Docker installation is needed for that option.
You can instead use an existing Authentik issuer and deploy only the bridge.

Your AWS identity needs permissions for CloudFormation, EC2/VPC networking,
IAM roles, Systems Manager, CloudFront, S3, ECR, CodeBuild and Secrets Manager.
Budget for the instances, disks, public IPv4 addresses, traffic, builds,
secrets and retained artifacts. Resources can continue incurring charges
until removed.

## Save the deployment settings once

Use one settings file per deployment. The examples use
`$HOME/.config/crystal-lattice/bridge.env`; choose another name if it already
exists and use that name throughout.

```bash
mkdir -p "$HOME/.config/crystal-lattice"
cp bridge-elixir/deploy/aws-ec2/oidc.env.example \
  "$HOME/.config/crystal-lattice/bridge.env"
chmod 600 "$HOME/.config/crystal-lattice/bridge.env"
```

Edit that file: choose your stack name and region. Leave the issuer example
until the new identity host is ready, or replace it now for an existing issuer.
The client ID and audience defaults match the committed Authentik blueprint.
Then load it:

```bash
source "$HOME/.config/crystal-lattice/bridge.env"
aws sts get-caller-identity
```

Check the account before proceeding. No access token, password or client
secret belongs in this configuration file.

## Prepare authentication and the first user

For a new AWS identity host, use the
[CloudFormation Authentik recipe](authentik-deployment.md#optional-cloudformation-identity-host):

```bash
bridge-elixir/deploy/authentik/aws/deploy.sh up \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"

bridge-elixir/deploy/authentik/aws/deploy.sh admin-password \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

The second command explicitly reveals the initial administrator password.
Keep it private. The host generates its other secrets; no `.env` editing or
custom-domain setup is required for this option.

Alternatively, follow the Compose setup in that guide on your own Docker/TLS
host. Use its identity-provider-only command when the bridge will run on EC2.
For an existing issuer, skip identity-host creation and keep its current
administrator credentials.

Then follow [Manage bridge users](authentik-users.md):

1. At the printed `AuthentikUrl`, sign in as `akadmin` using the initial
   password. For an existing issuer, use its administrator account.
2. Verify the `Crystal Bridge` application, invitation flow and `bridge-users`
   policy/group exist.
3. Create your first regular user and add it to `bridge-users`, or create a one-use
   invitation and enroll through it.
4. Record the issuer URL from the OAuth provider. With the committed blueprint,
   the public client ID and audience are both `crystal-bridge-public`.

Replace the example `BRIDGE_OIDC_ISSUER` in the saved settings file with the
printed `OidcIssuer`. For an existing provider, use its exact issuer, public
client ID and access-token audience. Reload the file:

```bash
source "$HOME/.config/crystal-lattice/bridge.env"
```

The user guide also covers inviting additional people, enabling optional
self-registration without automatically granting bridge access, approving a
registered user, and disabling access.

## Build and deploy

```bash
bridge-elixir/deploy/aws-ec2/build.sh \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"

bridge-elixir/deploy/aws-ec2/up.sh \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

The first command builds the image using CodeBuild and saves its ECR URI.
The second creates the EC2 origin and CloudFront edge, waits for public
health and checks the public authentication settings. CloudFront provisioning
can take tens of minutes. The scripts generate and privately save the bridge
signing secret and runtime settings under `bridge-elixir/deploy/aws-ec2/.state/`.
Keep those files private and retain them for later operations.

CloudFront can keep provisioning after its endpoint starts responding.
Wait for `up.sh` to finish successfully. To check progress in another
terminal, load the same settings file and run:

```bash
bridge-elixir/deploy/aws-ec2/status.sh \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

Record the printed `BridgeWebSocketUrl` and `BridgeHttpUrl`.
`BridgeHttpUrl` ends in `/health`; the bridge's base URL is the same address
with that suffix removed. The EC2 HTTP origin is restricted to CloudFront;
use the public HTTPS/WSS address for clients.

If a command fails, inspect the named stack's events in CloudFormation and
use `status.sh` before retrying with the same stack name and region.

## Log in and connect

In the local Crystal Lattice server configuration, set
`application.bridge_url` to the printed bridge WebSocket URL. The maintained
default configuration includes the bridge-auth application plugin; a custom
configuration must retain it. If `.crystal/profile.json` already contains
`bridge_url`, update it to the same address: that project setting takes
precedence over `application.bridge_url`. Record any previous values you
change.
Follow the [bridge-auth plugin's login
instructions](../../plugins/bridge-auth-app/README.md) to run:

```bash
crystal-lattice auth login bridge
```

Open the displayed device-login URL, enter its code if prompted, and sign in
as the user you created. After login completes, start the server with bridge
registration enabled:

```bash
crystal-lattice --server --enable-bridge
```

Confirm the local server registers. The [registered-server configuration
guide](../../application/python/docs/development/bridge-server-adapter.md)
describes the URL resolution and advanced options.
On mobile, add this bridge and use its global login action before selecting
a server. Use the same account. The server should appear and connect
without a six-digit pairing code.

Only currently connected servers belonging to that account appear. Keep the
server running while using it from another device. Desktop can also start
login through a directly connected local server.

The initial setup uses usernames and passwords. To offer Apple and Google,
follow the [social-provider setup](authentik-deployment.md#social-login).

## Check and maintain the deployment

Reload your saved settings in each new terminal before running the helpers.
Use the same stack name and region for status and later operations. Back up
the private bridge state and follow the
[Authentik backup guidance](authentik-deployment.md#backup-and-rollback)
before changing identity services.

The optional Authentik EC2 helper currently supports fresh installation and
restart. Profile/image upgrades on an existing identity host are not
implemented.

| Symptom | What to check |
|---|---|
| Login is denied | The account is active and belongs to `bridge-users` |
| Login succeeds but no server appears | The server process is running with bridge registration enabled, using the same bridge and account |
| `up.sh` reports no prebuilt image | Run `build.sh` with the same stack name, region and saved deployment state |
| Login cannot reach the issuer | The configured issuer is exact, uses HTTPS, and is reachable from the bridge, local server and app |

## Remove a deployment

Before retiring the bridge, log out on the clients and terminal and stop its
local server:

```bash
crystal-lattice auth logout bridge
```

Restore any previous local bridge URL if you changed an existing configuration.

Confirm the stack name and region, then delete the bridge runtime:

```bash
bridge-elixir/deploy/aws-ec2/down.sh \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

This deletes the runtime origin and edge, but keeps build artifacts. If you
also want to retire the builder and images, first confirm they are not used
by another deployment:

```bash
aws cloudformation delete-stack --region "$AWS_REGION" \
  --stack-name "$BRIDGE_STACK_NAME-builder"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" \
  --stack-name "$BRIDGE_STACK_NAME-builder"
aws ecr delete-repository --region "$AWS_REGION" \
  --repository-name "$BRIDGE_STACK_NAME/bridge" --force
```

`build.sh` prints the exact source bucket and object key. Remove that one
object with `aws s3api delete-object --bucket BUCKET --key KEY`. Remove a
source bucket only if you created it, it is empty, and no other
deployment uses it. Never recursively empty a shared bucket.

Delete the separate Authentik host only if no other service needs it and
you have backed up any users/data you want to retain:

```bash
bridge-elixir/deploy/authentik/aws/deploy.sh down \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

This deletes that dedicated host's database and generated secrets. Its `up`
output identifies the additional `authentik-source.tar.gz` object to remove.
If using your own Docker/TLS host, its data and reverse proxy are separate:
manage those resources through that host's deployment procedure.
Stopping a Compose project alone leaves persistent data.