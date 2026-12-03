#!/usr/bin/env python3
"""Resolve trusted proxy networks and validate Authentik's public URLs."""

import argparse
import ipaddress
import json
import re
import sys
from urllib.parse import urlsplit


DEFAULT_PROXY_CIDRS = (
    "127.0.0.0/8",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "fe80::/10",
    "::1/128",
)


def trusted_proxy_cidrs(entries: list[str]) -> str:
    if not isinstance(entries, list) or not entries:
        raise ValueError("CloudFront origin prefix list has no networks")
    networks = []
    for entry in entries:
        network = ipaddress.ip_network(entry, strict=True)
        if network.prefixlen == 0:
            raise ValueError("A trusted proxy network cannot cover the whole internet")
        networks.append(str(network))
    return ",".join(dict.fromkeys((*DEFAULT_PROXY_CIDRS, *networks)))


def validate_discovery(document: dict, issuer: str) -> None:
    if document.get("issuer") != issuer:
        raise ValueError("Authentik advertises an incorrect issuer; check trusted proxy networks")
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
            "Authentik login page has an incorrect API URL; check trusted proxy networks"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("cidrs", "discovery", "login"))
    parser.add_argument("expected_url", nargs="?")
    args = parser.parse_args()
    if args.mode == "cidrs":
        print(trusted_proxy_cidrs(json.load(sys.stdin)))
    elif not args.expected_url:
        parser.error("Provide the expected public URL")
    elif args.mode == "discovery":
        validate_discovery(json.load(sys.stdin), args.expected_url)
    else:
        validate_login_page(sys.stdin.read(), args.expected_url)


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from None