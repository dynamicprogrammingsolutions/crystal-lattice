#!/usr/bin/env python3
"""Validate Authentik's public URLs."""

import argparse
import json
import re
import sys
from urllib.parse import urlsplit


def validate_discovery(document: dict, issuer: str) -> None:
    if document.get("issuer") != issuer:
        raise ValueError("Authentik advertises an incorrect issuer; check the origin proxy HTTPS header")
    expected_host = urlsplit(issuer).netloc
    for key in (
        "authorization_endpoint",
        "token_endpoint",
        "jwks_uri",
        "device_authorization_endpoint",
    ):
        endpoint = urlsplit(document.get(key, ""))
        if endpoint.scheme != "https" or endpoint.netloc != expected_host:
            raise ValueError(f"Authentik advertises an insecure or incorrect {key}")


def validate_login_page(page: str, origin: str) -> None:
    match = re.search(r'\bapi:\s*\{\s*base:\s*["\']([^"\']+)', page)
    if not match or match[1] != origin.rstrip("/") + "/":
        raise ValueError(
            "Authentik login page has an incorrect API URL; check the origin proxy HTTPS header"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("discovery", "login"))
    parser.add_argument("expected_url")
    args = parser.parse_args()
    if args.mode == "discovery":
        validate_discovery(json.load(sys.stdin), args.expected_url)
    else:
        validate_login_page(sys.stdin.read(), args.expected_url)


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from None