import importlib.util
import json
import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]
AUTH = ROOT / "bridge-elixir/deploy/authentik"
SPEC = importlib.util.spec_from_file_location("proxy_config", AUTH / "aws/proxy_config.py")
proxy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proxy)


def discovery(scheme="https"):
    base = f"{scheme}://auth.example.com"
    return {
        "issuer": base + "/application/o/crystal-bridge/",
        "authorization_endpoint": base + "/application/o/authorize/",
        "token_endpoint": base + "/application/o/token/",
        "jwks_uri": base + "/application/o/crystal-bridge/jwks/",
        "device_authorization_endpoint": base + "/application/o/device/",
    }


def test_cloudfront_only_origin_sets_scheme_on_loopback_proxy_hop():
    template = (AUTH / "aws/host.yaml").read_text()
    assert "ViewerProtocolPolicy: https-only" in template
    assert "SourcePrefixListId: !Ref OriginPrefixListId" in template
    assert 'COMPOSE_PORT_HTTP="127.0.0.1:9001"' in template
    assert "proxy_pass http://127.0.0.1:9001;" in template
    assert "proxy_set_header X-Forwarded-Proto https;" in template


def test_http_issuer_is_rejected_even_when_discovery_returned_json_successfully():
    with pytest.raises(ValueError, match="incorrect issuer"):
        proxy.validate_discovery(
            discovery("http"), "https://auth.example.com/application/o/crystal-bridge/"
        )


def test_https_issuer_does_not_hide_an_http_token_endpoint():
    document = discovery()
    document["token_endpoint"] = "http://auth.example.com/application/o/token/"
    with pytest.raises(ValueError, match="token_endpoint"):
        proxy.validate_discovery(
            document, "https://auth.example.com/application/o/crystal-bridge/"
        )


def test_login_page_cannot_embed_the_http_api_address_that_browsers_block():
    with pytest.raises(ValueError, match="incorrect API URL"):
        proxy.validate_login_page(
            'api: {\nbase: "http://auth.example.com/",', "https://auth.example.com"
        )
    proxy.validate_login_page(
        'api: {\nbase: "https://auth.example.com/",', "https://auth.example.com"
    )
    proxy.validate_discovery(
        discovery(), "https://auth.example.com/application/o/crystal-bridge/"
    )


def test_real_compose_forwards_the_resolved_networks_to_both_identity_services():
    cidrs = "127.0.0.1/32,172.16.0.0/12"
    result = subprocess.run(
        [
            "docker", "compose", "--env-file", str(AUTH / ".env.example"),
            "-f", str(AUTH / "compose.yml"), "config", "--format", "json",
        ],
        env={**os.environ, "AUTHENTIK_LISTEN__TRUSTED_PROXY_CIDRS": cidrs},
        capture_output=True, text=True, check=True,
    )
    config = json.loads(result.stdout)
    for service in ("authentik-server", "authentik-worker"):
        assert config["services"][service]["environment"][
            "AUTHENTIK_LISTEN__TRUSTED_PROXY_CIDRS"
        ] == cidrs