"""SSRF guard for outbound HTTP (OAuth callbacks, OIDC discovery, webhooks).

Only public addresses are allowed; DNS results are checked for proxies, private
ranges and Fake-IP blocks before a request is made.
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket

import httpx


def public_url(raw: str, *, standard_ports_only: bool = True) -> httpx.URL:
    raw = raw.strip()
    if not raw or len(raw) > 8192 or any(ord(char) < 32 for char in raw):
        raise ValueError("Enter a valid public HTTP(S) URL.")
    url = httpx.URL(raw)
    if url.scheme not in {"http", "https"} or not url.host or url.userinfo:
        raise ValueError("Only HTTP(S) URLs without credentials are supported.")
    if standard_ports_only and url.port not in {None, 80 if url.scheme == "http" else 443}:
        raise ValueError("Only standard HTTP(S) ports are supported.")
    host = url.host.rstrip(".").lower()
    if "." not in host and ":" not in host or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("URL must point to a public host.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not _is_public(str(address)):
        raise ValueError("URL must point to a public IP address.")
    return url.copy_with(fragment=None)


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        # Genuine global unicast only. This also excludes IPv4-mapped and NAT64 addresses.
        return (
            ip.is_global
            and not ip.is_multicast
            and ip in ipaddress.ip_network("2000::/3")
            and ip.sixtofour is None
            and ip.teredo is None
        )
    return ip.is_global and not ip.is_multicast


async def _resolve_proxy_address(host: str, resolver: str) -> list[str]:
    # Ask the operator's HTTPS resolver only for the hostname, never the page URL.
    endpoint = httpx.URL(resolver)
    if endpoint.scheme != "https" or not endpoint.host or endpoint.userinfo:
        raise ValueError("The public DNS resolver must use HTTPS without credentials.")
    async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
        response = await client.get(
            endpoint, params={"name": host, "type": "A"}, headers={"Accept": "application/dns-json"}
        )
        response.raise_for_status()
        records = response.json().get("Answer") or []
    return [item["data"] for item in records if item.get("type") == 1]


async def public_addresses(url: httpx.URL) -> list[str]:
    host = url.raw_host.decode().strip("[]")
    records = await asyncio.get_running_loop().getaddrinfo(
        host,
        url.port or (443 if url.scheme == "https" else 80),
        type=socket.SOCK_STREAM,
    )
    addresses = list(dict.fromkeys(record[4][0] for record in records))
    resolver = os.getenv("STACKSPROUT_WEB_FETCH_DOH_URL", "").strip()
    synthetic = ipaddress.ip_network("198.18.0.0/15")
    parsed = [ipaddress.ip_address(address) for address in addresses]
    synthetic_only = bool(parsed) and all(
        (address.ipv4_mapped if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped else address)
        in synthetic for address in parsed
    )
    if synthetic_only:
        if not resolver:
            raise ValueError(
                "DNS returned proxy Fake-IP addresses (198.18.0.0/15). Use real DNS for the fetch host "
                "or configure STACKSPROUT_WEB_FETCH_DOH_URL with a trusted HTTPS resolver."
            )
        addresses = await _resolve_proxy_address(host, resolver)
    if not addresses or not all(_is_public(address) for address in addresses):
        raise ValueError("URL must resolve only to public IP addresses.")
    return addresses
