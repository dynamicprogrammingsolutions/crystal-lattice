# Bridge service documentation

Connect Crystal Lattice Control to your local servers across networks.
Servers connect outward to the bridge; account login and optional code
pairing control access.

## Start here

- [Connect through an existing bridge](quickstart.md#connect-to-an-existing-bridge).
- [Try a local bridge](quickstart.md#run-one-bridge-with-docker).
- [Deploy a bridge with user login on EC2](ec2-single-host.md), the recommended single-server installation.
- [Set up Authentik](authentik-deployment.md) on AWS or your own Docker host.
- [Create, invite and approve users](authentik-users.md).

## Other deployment options

- [Deploy with separate bridge and Authentik servers](ec2-bridge-with-user-login.md).
- [Standalone EC2 reference](../deploy/aws-ec2/README.md)
- [Fargate deployment](../deploy/aws-fargate/README.md)
- [Remote Docker deployment](remote-docker-deployment.md)
- [Advanced Docker, clustering and TLS](../PRODUCTION_DEPLOYMENT.md)

## Integration and development

- [Bridge protocol and transport reference](bridge-protocol.md)
- [Development index](development/index.md)
- [Architecture](development/architecture.md)
- [Testing](development/testing.md)
