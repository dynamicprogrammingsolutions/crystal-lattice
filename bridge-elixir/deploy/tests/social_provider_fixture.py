"""Disposable Authentik-side transport for the external provider boundary only.

The fixture mounts in a private Compose project. Codes are one-use local
files selected by the browser test. No production key or callback is used.
"""

import json
from pathlib import Path
import re
from time import time
from urllib.parse import urlsplit

import jwt
from requests import Response
from requests.adapters import BaseAdapter
from requests.sessions import Session


class ProviderAdapter(BaseAdapter):
    def send(self, request, **kwargs):
        from urllib.parse import parse_qs

        path = urlsplit(request.url).path
        if path.endswith("/.well-known/openid-configuration"):
            body = {
                "issuer": (
                    "https://appleid.apple.com"
                    if "appleid" in request.url
                    else "https://accounts.google.com"
                )
            }
        elif path in ("/auth/keys", "/oauth2/v3/certs"):
            key = jwt.algorithms.RSAAlgorithm.to_jwk(
                signing_key().public_key(), as_dict=True
            )
            body = {"keys": [{**key, "kid": "fixture", "alg": "RS256"}]}
        elif path in ("/auth/token", "/token"):
            args = parse_qs(request.body)
            code = args["code"][0]
            assert re.fullmatch("[a-f0-9]{32}", code)
            provider = "apple" if path == "/auth/token" else "google"
            assert args["client_id"] == ["test-" + provider]
            file = Path("/fixture") / code
            profile = json.loads(file.read_text())
            file.unlink()
            assert profile.pop("provider") == provider
            body = {"token_type": "Bearer", "access_token": code}
            if provider == "apple":
                body["id_token"] = jwt.encode(
                    {
                        "iss": "https://appleid.apple.com",
                        "aud": "test-apple",
                        "exp": int(time()) + 120,
                        **profile,
                    },
                    signing_key(),
                    algorithm="RS256",
                    headers={"kid": "fixture"},
                )
            else:
                (Path("/fixture") / (code + ".profile")).write_text(json.dumps(profile))
        elif path == "/oauth2/v1/userinfo":
            key = request.headers["Authorization"].split()[1]
            assert re.fullmatch("[a-f0-9]{32}", key)
            file = Path("/fixture") / (key + ".profile")
            body = json.loads(file.read_text())
            file.unlink()
        else:
            raise AssertionError("Unexpected provider request")
        response = Response()
        response.status_code = 200
        response._content = json.dumps(body).encode()
        response.url = request.url
        response.request = request
        return response

    def close(self):
        pass


def signing_key():
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    return load_pem_private_key(Path("/fixture/key.pem").read_bytes(), password=None)


def install():
    original = Session.__init__

    def initialize(self, *args, **kwargs):
        original(self, *args, **kwargs)
        for host in (
            "appleid.apple.com",
            "accounts.google.com",
            "www.googleapis.com",
            "oauth2.googleapis.com",
        ):
            self.mount("https://" + host + "/", ProviderAdapter())

    Session.__init__ = initialize
