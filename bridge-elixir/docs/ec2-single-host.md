# Deploy a bridge with user login on EC2

Install a Crystal Lattice bridge and Authentik on one EC2 instance, create your
user account, and connect your local server and apps. This is the recommended
AWS installation for personal use or a small group of friends. Account login
connects your own servers without a six-digit pairing code by default.

The instance runs the bridge, Authentik server and worker, PostgreSQL and
Nginx. It provides two generated CloudFront HTTPS addresses: one for login and
one for the bridge. Both use the same EC2 instance. You do not need your own
domain, certificate or local Docker installation.

For an existing identity provider or separate identity and bridge servers,
use the [separate-server EC2 guide](ec2-bridge-with-user-login.md).

## What you need

- A Git checkout of the revision you want to deploy. Image and Compose inputs
  come from its committed sources. Run the commands below from the repository
  root in Bash.
- AWS CLI credentials for the intended account, Python 3, OpenSSL and curl.
- An installed Crystal Lattice terminal/server with the bridge-auth plugin,
  and Crystal Lattice Control on desktop or mobile to connect to your servers.
- A new stack name, a chosen AWS region and an x86_64 instance type.

The default instance is `t3.small` with 2 GiB RAM and a 24 GB EBS disk. Choose
an instance type before deploying; this profile uses x86_64 images and an
x86_64 Amazon Linux AMI. For example, choose `t3.medium` for 4 GiB RAM.

For a new Authentik host, allow `ec2:DescribeInstanceTypeOfferings` so the
installer can choose an availability zone offering the selected instance type.
Updates keep the existing placement.

Your AWS identity needs permissions for CloudFormation, EC2/VPC networking,
IAM roles, Systems Manager associations and commands, CloudFront, S3, ECR,
CodeBuild and Secrets Manager. Budget for the instance, its disk and public
IPv4 address, CloudFront traffic, four Secrets Manager secrets, and build
artifacts. Resources continue incurring applicable charges until removed.

## Save the deployment settings once

Use one settings file per deployment. The examples use
`$HOME/.config/crystal-lattice/single-host-bridge.env`; choose another name if
that file already exists and use that name throughout.

```bash
mkdir -p "$HOME/.config/crystal-lattice"
cp bridge-elixir/deploy/aws-ec2-single-host/single-host.env.example \
  "$HOME/.config/crystal-lattice/single-host-bridge.env"
chmod 600 "$HOME/.config/crystal-lattice/single-host-bridge.env"
```

Edit that file and set:

| Setting | What to enter |
|---|---|
| `BRIDGE_STACK_NAME` | A new name for this installation, such as `crystal-personal`. |
| `AWS_REGION` | The AWS region, such as `eu-west-1`. |
| `ALLOW_AWS_DEPLOY` | Keep `1` to allow creation and removal of resources. |
| `BRIDGE_SINGLE_HOST_INSTANCE_TYPE` | Keep `t3.small`, or choose another x86_64 instance type. |

Then load the settings:

```bash
source "$HOME/.config/crystal-lattice/single-host-bridge.env"
aws sts get-caller-identity
```

The identity command shows the AWS account that will own the deployment.
The installer generates the secrets and configures the bridge's issuer
from the Authentik address it creates. You do not enter a password or issuer
URL in this settings file.

## Build and deploy

```bash
bridge-elixir/deploy/aws-ec2-single-host/deploy.sh build \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"

bridge-elixir/deploy/aws-ec2-single-host/deploy.sh up \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION" \
  --instance-type "$BRIDGE_SINGLE_HOST_INSTANCE_TYPE"
```

The first command builds the bridge image in CodeBuild and saves its ECR
address in local deployment state. The second creates one EC2 instance and
both CloudFront endpoints, starts Authentik and PostgreSQL, and configures
the bridge to use the generated issuer. It pulls the prebuilt image rather
than compiling it on the runtime host.

CloudFront provisioning can take tens of minutes. Wait for `up` to finish
successfully. To view status in another terminal, load the same settings file
and run:

```bash
bridge-elixir/deploy/aws-ec2-single-host/deploy.sh status \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

The deployment prints:

| Output | How to use it |
|---|---|
| `AuthentikUrl` | Open this address to administer users. |
| `OidcIssuer` | The identity-provider address already configured on the bridge. |
| `BridgeWebSocketUrl` | Use this bridge URL in your local server and mobile app. |
| `BridgeHttpUrl` | The bridge's public health address, ending in `/health`. |
| `InstanceId` | The single EC2 instance running the services. |

Keep the private deployment state under
`bridge-elixir/deploy/aws-ec2-single-host/.state/` for subsequent operations.
Use the same stack name, region and settings file each time.

## Create your first user

Retrieve the initial administrator password:

```bash
bridge-elixir/deploy/aws-ec2-single-host/deploy.sh admin-password \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

This command explicitly prints the initial password. Keep it private.
Open the printed `AuthentikUrl` in your browser and sign in as `akadmin`.
Select **Admin interface**, or append `/if/admin/` to the hostname. If the
user dashboard says **No Applications available**, switch to the Admin
interface to create your bridge user.

1. Open **Directory > Users** and select **New User**. Choose **External User**
   and select **Next**.
2. Enter a **Username** such as `demo-user`, a **Display Name** and an
   **Email Address**. Leave **Active** enabled and keep the default **Path**.
   Select **Create**.
3. In **Directory > Users**, open the new user's username. On the **Overview**
   tab, under **Recovery**, select **Set password**. Enter the password you
   will use for bridge login and select **Set Password**.
4. On that same user's **Groups** tab, select **Add to existing group**.
   Beside **Groups to add**, select the **+** button, select `bridge-users`,
   and select **Confirm**. Back in the add-group dialog, select **Add**.

Membership of `bridge-users` grants this account access to the bridge. Use
this regular account for terminal and mobile login; keep the administrator
account for administration.

For invitations, optional self-registration, approving registered users and
disabling access, see [Manage bridge users](authentik-users.md).

## Log in and connect

In your local Crystal Lattice [server configuration](../../application/python/docs/configuration.md),
set `application.bridge_url` to the printed `BridgeWebSocketUrl`. The default
configuration includes the bridge-auth application plugin; a custom
configuration must retain it. If `.crystal/profile.json` already contains a
`bridge_url` override, update that value to the same address.

Start login from the local server's project directory:

```bash
crystal-lattice auth login bridge
```

Open the displayed device-login URL in a private browser window, enter its
code if prompted, and sign in as the regular user you created. This keeps
the login separate from your administrator browser session. After login
completes, start the server with bridge registration enabled:

```bash
crystal-lattice --server --enable-bridge
```

Keep the server running while you connect from Crystal Lattice Control. On
mobile, add your new bridge using **Add New Bridge**, enter the printed
`BridgeWebSocketUrl`, and select **Connect to Bridge**. Complete the offered
login with the same account, then select your registered server to connect
without a six-digit code. Only currently connected servers belonging to that
account appear. Desktop can also start login through a directly connected
local server.

The initial setup uses usernames and passwords. To offer Apple and Google,
follow the [social-provider setup](authentik-deployment.md#social-login).
To require six-digit pairing in addition to account login, add
`export BRIDGE_PAIRING_MODE=required` to the saved settings file before
deploying, and source the file again.

## Add the administration portal

Use this add-on when you want [invitation and access management](../../bridge-admin/docs/index.md)
for the managed single-host installation. The existing account issuer and
bridge keep their addresses. New installations serve the portal at the bridge
address. An existing separate portal keeps its CloudFront address.
Authentication still works if the portal is stopped.
The generated CloudFront endpoint uses HTTPS for clients. As with the
existing endpoints, the connection from CloudFront to the instance uses
HTTP. To terminate HTTPS directly on your server, use the [prepared host
instructions](remote-docker-deployment.md#add-the-administration-portal).
Allow a maintenance window when adding or changing the identity profile.
The server and worker may restart, interrupting a login in progress.

1. Back up the [identity data and configuration](authentik-deployment.md#backup-and-rollback).
   Keep an off-host backup. Preserve the deployment settings, credentials,
   previous Git revision and any unused invitation links.
2. Choose a regular active Authentik user with a monitored email address to
   administer the bridge. You can create one using the first three steps of
   [Create your first user](#create-your-first-user). Bridge usage is a
   separate permission. Never use `akadmin` as the portal operator.
3. Install Python 3.11 with `boto3` and `requests` in your deployment
   environment. Use the same AWS account, region and local state as the
   installation. You need permission to deploy another builder and CloudFront
   stack, attach the instance role policy, read and write Secrets Manager
   values and run SSM commands. Budget for the extra build,
   storage and two secrets. Check available memory, swap and disk before
   installing. A small host can slow down during simultaneous sign-ins.
   The [capacity checks](development/specifications/bridge-deployment/testing-strategy.md#five-service-capacity-and-isolation)
   used 2 GiB of temporary swap. The installer does not add swap.
4. Add the following exports to the private deployment file. Use the settings
   from your SMTP relay. The example uses STARTTLS. For implicit TLS use the
   relay's corresponding port, set `USE_TLS` to `false` and `USE_SSL` to
   `true`. Keep passwords out of shell history. Use the actual variable
   names shown below.

```bash
export AUTHENTIK_EMAIL__FROM='bridge@example.org'
export AUTHENTIK_EMAIL__HOST='smtp.example.org'
export AUTHENTIK_EMAIL__PORT=587
export AUTHENTIK_EMAIL__USE_TLS=true
export AUTHENTIK_EMAIL__USE_SSL=false
export AUTHENTIK_EMAIL__USERNAME='replace-with-your-smtp-user'
export AUTHENTIK_EMAIL__PASSWORD='replace-with-your-smtp-password'
export BRIDGE_ADMIN_OPEN_REGISTRATION=false
```

Keep registration closed for invitation-only access. Set it to `true` to
let people request approval. Authentik sends the email for both workflows.

From the repository root, build the release, configure its endpoint and
install it. Replace `operator` with the exact username you chose.

```bash
source "$HOME/.config/crystal-lattice/single-host-bridge.env"
portal=bridge-elixir/deploy/aws-ec2-single-host
args=(--stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION")
"$portal/portal-build.sh" "${args[@]}"
python "$portal/portal.py" edge "${args[@]}"
python "$portal/portal.py" up "${args[@]}" --operator operator
```

Open the printed `PortalUrl` and select **Sign in**. On the account page,
choose **Administration** and then **Invitations**. Select **Invite user**,
enter an email or assign a username, and choose **Create invitation**. Copy the
link privately or choose **Send email** for an email invitation. Creation alone
sends no message. See [account and invitation help](../../bridge-admin/docs/index.md).

The first shared installation enables cookie isolation and restarts the bridge.
Clients reconnect at the same address. Use `/health` for bridge health and
`/api/public` for the portal. Open `/if/admin/` on the Authentik hostname for
identity administration. Its root now redirects to the bridge. A host created
before shared routing support needs the updated bridge image and Compose
configuration before installing a shared portal. Keep existing separate portals
on their original address during upgrades.

For subsequent releases, build from the new commit and run `up` again
without `--operator`. Reuse the same SMTP and registration settings. If the
instance DNS changes, run `edge` again first. Keep the printed `PortalRevision`
for each release. To switch back to a previously built, compatible version,
use `python "$portal/portal.py" up "${args[@]}" --revision "$previous_revision"`
with its full commit hash and matching configuration. This reapplies the
matching portal flows and image. It preserves current user data. It does
not reverse account decisions or restore a database. The installer stores
a private database dump and deployment files in `.portal-releases/backup.*`
beneath `/opt/crystal-authentik/deploy/authentik` on the host. Review disk
usage and keep independent backups of the original issuer and signing keys.

## Maintain the deployment

Reload your saved settings in each new terminal before running the helpers.
Use the same stack name and region for status and later operations. Back up
the identity database, signing material and data following the
[Authentik backup guide](authentik-deployment.md#backup-and-rollback).
Data lives on the EC2 host's disk; rebooting the instance preserves it.
Authentik profile/image upgrades are not implemented by this helper.

## Remove a deployment

Sign out on each client. If Desktop is connected directly to the server,
choose **Log out of bridge** in the server actions before stopping it.
Other workspaces using the same server configuration share that sign-in.
Stop the local server. To prevent future renewal, [withdraw access and
revoke refresh grants](authentik-users.md#enable-suspend-or-remove-access).

Load the same settings file. If you installed the portal, remove its two
stacks **only when retiring the installation**. This removes its public
endpoint, credentials, role policy and build project. Keep the portal
stack in place while using the bridge installation.

```bash
for suffix in portal portal-builder; do
  aws cloudformation delete-stack --region "$AWS_REGION" --stack-name "$BRIDGE_STACK_NAME-$suffix"
  aws cloudformation wait stack-delete-complete --region "$AWS_REGION" --stack-name "$BRIDGE_STACK_NAME-$suffix"
done
```

Then remove the runtime.

```bash
bridge-elixir/deploy/aws-ec2-single-host/deploy.sh down \
  --stack-name "$BRIDGE_STACK_NAME" --region "$AWS_REGION"
```

**This deletes the EC2 host, identity database, users, signing material,
generated secrets and both CloudFront endpoints.** Retain a backup if you
need that data.

The builder, images and source artifacts remain separate. If no other
deployment uses this stack's image, remove the builder and repository:

```bash
aws cloudformation delete-stack --region "$AWS_REGION" \
  --stack-name "$BRIDGE_STACK_NAME-builder"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" \
  --stack-name "$BRIDGE_STACK_NAME-builder"
aws ecr delete-repository --region "$AWS_REGION" \
  --repository-name "$BRIDGE_STACK_NAME/bridge" --force
```

The build prints the source bucket and bridge object key. Remove that object
and `$BRIDGE_STACK_NAME/authentik-source.tar.gz` from the same bucket using
`aws s3api delete-object`. For the portal, remove its build inputs under
`$BRIDGE_STACK_NAME/portal/` in that bucket. Delete a bucket only if it is empty, exclusively
owned by this installation and unused by other deployments.
