# Deploy a bridge with a separate Authentik server on EC2

Use this installation when you want separate identity and bridge servers, or
already have an Authentik issuer. For personal use or a small group of friends,
start with the [recommended single-server EC2 guide](ec2-single-host.md).

This installation connects your local server and apps with your account.
Six-digit pairing is disabled by default.

## What you need

- A Git checkout of the revision you want to deploy. Image builds use its
  committed sources. Run the commands below from the repository root in Bash.
- AWS CLI credentials for the intended account, Python 3, OpenSSL and curl.
  The AWS permissions and cost categories are listed in the
  [standalone EC2 guide](../deploy/aws-ec2/README.md).
- An installed Crystal Lattice terminal/server with the bridge-auth plugin,
  and Crystal Lattice Control on desktop or mobile to connect to your servers.
- For a new Authentik installation: the separate CloudFormation identity-host
  helper below, or your own Docker Compose v2 host with public HTTPS.
- A unique stack name and a chosen AWS region.

The new AWS setup creates two EC2 hosts: one for Authentik and PostgreSQL,
and one for the bridge. Each has a generated CloudFront HTTPS endpoint.
No custom domain or local Docker installation is needed for that option.
You can instead use an existing Authentik issuer and deploy only the bridge.

For a new Authentik host, allow `ec2:DescribeInstanceTypeOfferings` so the
installer can choose an availability zone offering the selected instance type.
Updates keep the existing placement.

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

The identity command shows the AWS account that will own the deployment.
No access token, password or client secret belongs in this configuration file.

## Prepare authentication and the first user

For a new AWS identity host, use the
[CloudFormation Authentik recipe](authentik-deployment.md#separate-cloudformation-identity-host):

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

Open the printed `AuthentikUrl` in your browser and sign in as `akadmin` using
the password from the second command. For an existing issuer, use its
administrator account. Select **Admin interface**, or append `/if/admin/` to
that hostname. If the user dashboard says **No Applications available**, switch
to the Admin interface to create your bridge user.

Create your first regular bridge user in the Admin interface:

1. Open **Directory > Users** and select **New User**. Choose **External User**
   and select **Next**.
2. Enter a **Username** such as `demo-user`, a **Display Name** and an
   **Email Address**. Leave **Active** enabled and keep the default **Path**.
   Select **Create**.
3. In **Directory > Users**, open the new user's username. On the **Overview**
   tab, find **Recovery** and select **Set password**. Enter the password you
   will use for bridge login and select **Set Password**.
4. On that same user's **Groups** tab, select **Add to existing group**.
   Beside **Groups to add**, select the **+** button, select `bridge-users`
   in the group list, and select **Confirm**. Back in the add-group dialog,
   select **Add**.

Membership of `bridge-users` grants this account access to the bridge.
Use this regular username and password for the terminal and mobile login
later in this guide. Keep the administrator account for administration.

Replace the example `BRIDGE_OIDC_ISSUER` in the saved settings file with the
printed `OidcIssuer`, including its trailing slash. With the committed
blueprint, keep both `BRIDGE_OIDC_CLIENT_ID` and `BRIDGE_OIDC_AUDIENCE` set to
`crystal-bridge-public`. For an existing provider, use its exact issuer, public
client ID and access-token audience. Reload the file:

```bash
source "$HOME/.config/crystal-lattice/bridge.env"
```

For invitations, optional self-registration, approving registered users and
disabling access, see [Manage bridge users](authentik-users.md).

## Build and deploy

```bash
bridge-elixir/deploy/aws-ec2/build.sh \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"

bridge-elixir/deploy/aws-ec2/up.sh \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

The first command builds the image using CodeBuild and saves its ECR URI.
The second creates the EC2 origin and CloudFront edge and prints the public
connection URLs when the deployment is ready. CloudFront provisioning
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
`application.bridge_url` to the printed bridge WebSocket URL. The default
configuration includes the bridge-auth application plugin; a custom
configuration must retain it. If `.crystal/profile.json` already contains
`bridge_url`, update it to the same address: that project setting takes
precedence over `application.bridge_url`. Record any previous values you
change.
Follow the [bridge-auth plugin's login
instructions](../../plugins/bridge-auth-app/README.md) to run:

```bash
crystal-lattice auth login bridge
```

Open the displayed device-login URL in a private browser window, enter its
code if prompted, and sign in as the regular user you created. This keeps the
login separate from your administrator browser session. After login completes,
start the server with bridge registration enabled:

```bash
crystal-lattice --server --enable-bridge
```

Keep this server running while you connect from Crystal Lattice Control.
On mobile, add this bridge and choose **Log in** on its entry. Use the
same account, then select your registered server to connect
without a six-digit pairing code.

Only currently connected servers belonging to that account appear. Desktop
can also start login through a directly connected local server.
For URL resolution and advanced options, see the [registered-server
configuration guide](../../application/python/docs/development/bridge-server-adapter.md).

The initial setup uses usernames and passwords. To offer Apple and Google,
follow the [social-provider setup](authentik-deployment.md#social-login).

## Maintain the deployment

Reload your saved settings in each new terminal before running the helpers.
Use the same stack name and region for status and later operations. Back up
the private bridge state and follow the
[Authentik backup guidance](authentik-deployment.md#backup-and-rollback)
before changing identity services.

The separate Authentik EC2 helper currently supports fresh installation and
restart. Profile/image upgrades on an existing identity host are not
implemented.

## Remove a deployment

Sign out on each client. If Desktop is connected directly to the server,
choose **Log out of bridge** in the server actions before stopping it.
Other workspaces using the same server configuration share that sign-in.
Stop the local server. To prevent future renewal, [withdraw access and
revoke refresh grants](authentik-users.md#enable-suspend-or-remove-access).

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