# Single-host EC2 deployment

Run Authentik, PostgreSQL and the bridge on one x86_64 EC2 instance, with two
generated HTTPS endpoints. This is the recommended EC2 installation for
personal use and a small group of friends. Follow the [installation guide](../../docs/ec2-single-host.md).
The [separate-server deployment](../../docs/ec2-bridge-with-user-login.md) is
available for an existing issuer or separate identity host.

`deploy.sh --help` lists the entry-point actions. `--instance-type` overrides
the default `t3.small`; `BRIDGE_SINGLE_HOST_STATE_DIR` changes the private local
state directory. `--json` on `up` emits the endpoints and instance ID for
integration consumers. `admin-password` and `admin-token` explicitly reveal
administrator credentials; keep their output private.


For the [administration add-on](../../docs/ec2-single-host.md#add-the-administration-portal),
`portal-build.sh` packages the committed portal image and managed identity
profile. `portal.py edge` creates the secret references and reuses the bridge
address on new installs. It preserves an existing separate distribution. `portal.py up` deploys the profile and matching image with SSM.
The add-on reuses the original host and requires separate removal before
retiring the base stack.
