"""Restricted outbound HTTP transport for configured model providers."""
import http.client
import ipaddress
import json
import socket
import ssl
from urllib.parse import urlsplit

from app.config import get_settings

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class ProviderError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def allowed_address(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        return False
    if ip.is_global:
        return True
    try:
        networks = [ipaddress.ip_network(item.strip(), strict=True) for item in get_settings().model_allowed_private_cidrs.split(",") if item.strip()]
    except ValueError as exc:
        raise ProviderError("invalid_network_policy") from exc
    return any(ip.version == network.version and ip in network for network in networks)


def resolve_public_address(host: str, port: int):
    try:
        results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError) as exc:
        raise ProviderError("unreachable") from exc
    addresses = list(dict.fromkeys(result[4][0] for result in results))
    if not addresses or any(not allowed_address(address) for address in addresses):
        raise ProviderError("address_blocked")
    return addresses[0]


def provider_request(base_url: str, path: str, credential: str | None, payload: dict | None = None):
    try:
        url = urlsplit(base_url)
        port = url.port or (443 if url.scheme == "https" else 80)
    except ValueError as exc:
        raise ProviderError("invalid_url") from exc
    if url.scheme not in ("https", "http") or not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment:
        raise ProviderError("invalid_url")
    if credential and (not credential.isascii() or "\r" in credential or "\n" in credential):
        raise ProviderError("invalid_credential")
    address = resolve_public_address(url.hostname, port)
    connection = http.client.HTTPConnection(url.hostname, port, timeout=10)
    sock = None
    try:
        sock = socket.create_connection((address, port), timeout=10)
        if url.scheme == "https":
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=url.hostname)
        connection.sock = sock
        headers = {"Accept": "application/json"}
        if credential:
            headers["Authorization"] = f"Bearer {credential}"
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        connection.request("POST" if payload is not None else "GET", url.path.rstrip("/") + path, body=data, headers=headers)
        response = connection.getresponse()
        if 300 <= response.status < 400:
            raise ProviderError("redirect_blocked")
        if response.status in (401, 403):
            raise ProviderError("authentication_failed")
        if response.status >= 400:
            raise ProviderError("provider_error")
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ProviderError("invalid_response")
        try:
            return json.loads(body)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ProviderError("invalid_response") from exc
    except (socket.timeout, TimeoutError) as exc:
        raise ProviderError("timeout") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise ProviderError("unreachable") from exc
    finally:
        connection.close()
        if sock is not None:
            sock.close()
