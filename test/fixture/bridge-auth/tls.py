"""HTTPS identity origins for the real mobile account acceptance fixture."""

import base64
import copy
import hashlib
import json
from pathlib import Path
import secrets
from urllib.parse import urlsplit

import certifi


def configure(fixture, config, auth_port, bridge_port, free_port):
    directory = fixture.directory
    certificates = directory / "certificates"
    certificates.mkdir(mode=0o700)
    ca = certificates / "root.pem"
    ca_key = certificates / "root.key"
    certificate = certificates / "server.pem"
    key = certificates / "server.key"
    fixture.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "2",
            "-subj",
            "/CN=Crystal Bridge Native Test CA",
            "-keyout",
            str(ca_key),
            "-out",
            str(ca),
            "-addext",
            "basicConstraints=critical,CA:TRUE",
        ]
    )
    fixture.run(
        [
            "openssl",
            "req",
            "-new",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-subj",
            "/CN=127.0.0.1",
            "-keyout",
            str(key),
            "-out",
            str(certificates / "server.csr"),
        ]
    )
    extensions = certificates / "extensions"
    extensions.write_text(
        "subjectAltName=IP:127.0.0.1,DNS:localhost\n"
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
    )
    fixture.run(
        [
            "openssl",
            "x509",
            "-req",
            "-in",
            str(certificates / "server.csr"),
            "-CA",
            str(ca),
            "-CAkey",
            str(ca_key),
            "-CAcreateserial",
            "-days",
            "2",
            "-extfile",
            str(extensions),
            "-out",
            str(certificate),
        ]
    )
    for private in (key, ca_key):
        private.chmod(0o600)
    fixture.run(
        [
            "openssl",
            "x509",
            "-in",
            str(certificate),
            "-pubkey",
            "-noout",
            "-out",
            str(certificates / "public.pem"),
        ]
    )
    fixture.run(
        [
            "openssl",
            "pkey",
            "-pubin",
            "-in",
            str(certificates / "public.pem"),
            "-outform",
            "DER",
            "-out",
            str(certificates / "public.der"),
        ]
    )
    spki = base64.b64encode(
        hashlib.sha256((certificates / "public.der").read_bytes()).digest()
    ).decode()
    bundle = certificates / "requests-ca.pem"
    bundle.write_text(Path(certifi.where()).read_text() + "\n" + ca.read_text())
    fixture.state.update(caBundle=str(bundle), caCertificate=str(ca), trustedSpki=spki)
    fixture.env["REQUESTS_CA_BUNDLE"] = str(bundle)
    first_tls = urlsplit(fixture.state["authUrl"]).port
    second_tls, second_bridge, second_backend = free_port(), free_port(), free_port()
    second_base = f"https://127.0.0.1:{second_tls}"
    secondary = {
        **fixture.state,
        "authUrl": second_base,
        "issuer": second_base + "/application/o/crystal-bridge/",
        "bridgeUrl": f"ws://127.0.0.1:{second_bridge}/ws/websocket",
        "bridgeHttpUrl": f"http://127.0.0.1:{second_bridge}",
        "baseUrl": f"http://127.0.0.1:{second_backend}",
        "port": second_backend,
        "serverId": "bridge-session-other-server",
        "credential": str(directory / "secondary/terminal-credential.json"),
    }
    fixture.state["secondary"] = secondary
    second_service = copy.deepcopy(config["services"]["bridge"])
    second_service["environment"].update(
        PORT=str(second_bridge), BRIDGE_OIDC_ISSUER=secondary["issuer"]
    )
    second_service["healthcheck"]["test"] = [
        "CMD-SHELL",
        f"wget -qO- http://127.0.0.1:{second_bridge}/health >/dev/null",
    ]
    config["services"]["bridge-secondary"] = second_service
    matching_port = free_port()
    matching = copy.deepcopy(config["services"]["bridge"])
    matching["environment"]["PORT"] = str(matching_port)
    matching["healthcheck"]["test"] = [
        "CMD-SHELL",
        f"wget -qO- http://127.0.0.1:{matching_port}/health >/dev/null",
    ]
    config["services"]["bridge-matching"] = matching
    fixture.state["matchingBridgeHttpUrl"] = f"http://127.0.0.1:{matching_port}"
    for port in (first_tls, second_tls, second_bridge, matching_port):
        config["services"]["authentik-server"]["ports"].append(
            {
                "host_ip": "127.0.0.1",
                "target": port,
                "published": str(port),
            }
        )
    nginx = directory / "nginx.conf"
    nginx.write_text(
        "log_format cl_native '$server_port $uri $status';\n"
        "access_log /var/log/nginx/access.log cl_native;\n"
        + "\n".join(
            f"""
server {{
    listen {port} ssl;
    server_name localhost 127.0.0.1;
    ssl_certificate /certificates/server.pem;
    ssl_certificate_key /certificates/server.key;
    location / {{
        proxy_pass http://127.0.0.1:{auth_port};
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_buffering off;
    }}
}}
"""
            for port in (first_tls, second_tls)
        )
    )
    config["services"]["identity-edge"] = {
        "image": "public.ecr.aws/docker/library/nginx:stable-alpine",
        "network_mode": "service:authentik-server",
        "depends_on": {"authentik-server": {"condition": "service_started"}},
        "volumes": [
            {
                "type": "bind",
                "source": str(nginx),
                "target": "/etc/nginx/conf.d/default.conf",
                "read_only": True,
            },
            {
                "type": "bind",
                "source": str(certificates),
                "target": "/certificates",
                "read_only": True,
            },
        ],
    }
    fixture.write()
    (directory / "compose.json").write_text(json.dumps(config))
    (directory / "compose.json").chmod(0o600)
    fixture.run(fixture.compose("build", "bridge", "bridge-secondary"))
    image = fixture.state["project"] + "-bridge"
    store = fixture.run(
        [
            "docker",
            "run",
            "--rm",
            "--entrypoint",
            "readlink",
            image,
            "-f",
            "/app/_build/prod/lib/castore/priv/cacerts.pem",
        ],
        private=True,
    ).strip()
    original = fixture.run(
        [
            "docker",
            "run",
            "--rm",
            "--entrypoint",
            "cat",
            image,
            store,
        ],
        private=True,
    )
    bridge_ca = certificates / "bridge-ca.pem"
    bridge_ca.write_text(original + "\n" + ca.read_text())
    for service in ("bridge", "bridge-secondary", "bridge-matching"):
        config["services"][service].setdefault("volumes", []).append(
            {
                "type": "bind",
                "source": str(bridge_ca),
                "target": store,
                "read_only": True,
            }
        )


def start_secondary(fixture, browser, admin, group, environment):
    directory = fixture.directory / "secondary"
    (directory / "accounts").mkdir(mode=0o700, parents=True)
    account = {"username": "bridge-visitor", "password": secrets.token_urlsafe(24)}
    user = admin(
        "POST",
        "core/users/",
        json={
            "username": account["username"],
            "name": "Bridge visitor",
            "is_active": True,
            "groups": [group["pk"]],
        },
    )
    admin(
        "POST",
        f"core/users/{user['pk']}/set_password/",
        json={"password": account["password"]},
    )
    path = directory / "accounts/owner-login.json"
    path.write_text(json.dumps(account))
    path.chmod(0o600)
    secondary = type(fixture)(directory)
    secondary.state = fixture.state["secondary"]
    secondary.env.update(fixture.env)
    secondary.write()
    with environment({"BRIDGE_E2E_URL": secondary.state["bridgeUrl"]}):
        browser.terminal_login(
            Path(fixture.state["root"]), directory, secondary.state["authUrl"]
        )
    secondary.start_backend()
    secondary.assert_registered()
