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
