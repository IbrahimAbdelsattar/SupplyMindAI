"""Client IP resolution that a caller cannot spoof with X-Forwarded-For."""
from __future__ import annotations

import ipaddress

from starlette.requests import Request


def _is_public(value: str) -> bool:
    try:
        return ipaddress.ip_address(value).is_global
    except ValueError:
        return False


def get_client_ip(request: Request) -> str:
    """Return the address of the client that reached our outermost proxy.

    Every proxy appends the peer it saw, so only the right-hand end of
    X-Forwarded-For is trustworthy; everything to the left is whatever the
    client chose to send. Walk from the socket peer leftwards past our own
    proxies (private addresses) and stop at the first public address.
    """
    peer = request.client.host if request.client else "unknown"
    if _is_public(peer):
        return peer

    forwarded = [
        part.strip()
        for part in ",".join(request.headers.getlist("X-Forwarded-For")).split(",")
        if part.strip()
    ]
    for candidate in reversed(forwarded):
        if _is_public(candidate):
            return candidate

    # Purely internal traffic (LAN, health checks): the nearest proxy's view.
    if forwarded:
        try:
            return str(ipaddress.ip_address(forwarded[-1]))
        except ValueError:
            pass
    return peer
