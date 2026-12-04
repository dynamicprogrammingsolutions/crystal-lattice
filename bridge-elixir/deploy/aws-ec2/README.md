# AWS EC2 Bridge Deployment

This directory contains AWS CLI driven deployment helpers for the Crystal Lattice bridge using one EC2 Docker host and a generated CloudFront HTTPS/WSS URL.

For a new installation with user login, use the recommended
[single-server EC2 guide](../../docs/ec2-single-host.md), which installs the
bridge and Authentik together. This directory deploys the bridge alone and
supports a separate identity host or an existing issuer. The Fargate helpers
under `deploy/aws-fargate/` remain available.

Image builds use the Dockerfile, entrypoint, Mix files, config and library
sources from **the checked-out Git commit**. Commit image changes before
building. Local credentials, `.env`, deployment state and backups are not
part of the build context. The standalone source-boundary check runs without
AWS credentials: `bash deploy/tests/image-context.sh` from `bridge-elixir`.

## Prerequisites

- AWS CLI configured locally.
- Permission to create S3 buckets/objects, CloudFormation stacks, VPC networking, EC2 instances, IAM roles, SSM commands, and CloudFront distributions.
- `ALLOW_AWS_DEPLOY=1` for commands that create or delete AWS resources.

For account login and first-user setup, follow
[Deploy with a separate Authentik server](../../docs/ec2-bridge-with-user-login.md).
It includes identity-provider prerequisites, a saved configuration file,
user administration, connection checks and deployment removal.

## Default Secure Setup

```bash
cd bridge-elixir
ALLOW_AWS_DEPLOY=1 deploy/aws-ec2/build.sh \
  --profile secure \
  --stack-name crystal-lattice-bridge \
  --region us-east-1

ALLOW_AWS_DEPLOY=1 deploy/aws-ec2/up.sh \
  --profile secure \
  --stack-name crystal-lattice-bridge \
  --region us-east-1
```

The script prints:

```text
BridgeHttpUrl=https://<cloudfront-domain>/health
BridgeWebSocketUrl=wss://<cloudfront-domain>/ws/websocket
CloudFrontDomain=<cloudfront-domain>
```

`build.sh` uploads a source bundle to S3, uses CodeBuild to build the Docker image, pushes it to ECR, and records the image URI in local deploy state. `up.sh` only deploys prebuilt images and fails when the build step has not run for the stack.

## Down

Delete runtime resources:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-ec2/down.sh --profile secure --stack-name crystal-lattice-bridge --region us-east-1
```

The CodeBuild project, ECR repository, and source bundle are build artifacts and are not removed by `down.sh`.

## Tests

```bash
aws --region us-east-1 cloudformation validate-template --template-body file://deploy/aws-ec2/builder.yaml
aws --region us-east-1 cloudformation validate-template --template-body file://deploy/aws-ec2/secure-origin.yaml
aws --region us-east-1 cloudformation validate-template --template-body file://deploy/aws-ec2/secure-edge.yaml
ALLOW_AWS_DEPLOY=1 deploy/aws-ec2/tests/smoke_secure.sh
```
## Choose who may connect

Set these variables in the shell running `up.sh`. The same settings apply to the combined EC2 guide and secure Fargate. The OIDC issuer must be reachable by both the bridge and clients. The CloudFormation stacks deploy the bridge. Deploy the identity provider using the [Authentik guide](../../docs/authentik-deployment.md).

```bash
export BRIDGE_AUTH_MODE=oidc BRIDGE_PAIRING_MODE=disabled
export BRIDGE_OIDC_ISSUER=https://auth.example.org/application/o/crystal-bridge/
export BRIDGE_OIDC_CLIENT_ID=crystal-bridge BRIDGE_OIDC_AUDIENCE=crystal-bridge
```

Copy the exact issuer, client ID and access-token audience from your provider. Choose `BRIDGE_PAIRING_MODE=required` to retain six-digit pairing after login. For pairing without user accounts, set `BRIDGE_AUTH_MODE=static_server_token`, `BRIDGE_PAIRING_MODE=required` and `BRIDGE_SERVER_TOKEN_SECRET_ARN` to an existing same-region Secrets Manager secret containing the raw registration token under the default Secrets Manager encryption key. Set `application.bridge.server_token` privately on each permitted server. The compatibility default `local_open` permits any server to register.

The secure profile accepts HTTPS/WSS at CloudFront. CloudFront reaches the HTTP origin through a security group restricted to its origin-facing prefix list. Use the CloudFront URL for clients. The deployment checks `/bridge/v1/authentication` against the requested settings. Preserve the private `.state` file for updates and Fargate restarts. To change an existing EC2 profile, provision a fresh stack, verify the descriptor and a connection, then switch clients. Keep the previous stack available for rollback during cutover.

Budget for CodeBuild minutes, EC2, EBS, public IPv4, transfer, Secrets Manager, ECR, S3 and logs. Fargate secure also uses an ALB, ECS tasks and service discovery. The deployer needs Secrets Manager and prefix-list lookup permissions in addition to the build and runtime permissions above. `down.sh` removes runtime stacks. Inventory the exact builder stack, repository and source object before removing test artifacts. A source bucket can be shared among several stacks.

Run `bash bridge-elixir/deploy/tests/aws-access.sh` from the repository root to exercise the deployment scripts using a recording AWS CLI. For a running stack, use the public endpoint and the SDK external-mode integration test. Supply the same registration token privately through `BRIDGE_E2E_SERVER_TOKEN` for static mode.

```bash
export BRIDGE_E2E_MODE=external BRIDGE_E2E_URL='wss://<cloudfront-domain>/ws/websocket'
npm --workspace @crystal-lattice/frontend-sdk run integration:bridge -- -t 'supports HTTP-only large JSON'
```
