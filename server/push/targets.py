"""Validation of push addresses that clients send to the server.

The server later makes HTTP requests to these addresses, so a Web Push endpoint is accepted
only if it belongs to a known browser push service. Anything else (private hosts, IP
addresses, other sites) is refused: otherwise a subscription could be used to make the
server send requests wherever a stranger wants.
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

# Exact hosts and allowed parent domains of browser push services.
PUSH_SERVICE_HOSTS = frozenset(
    {
        "fcm.googleapis.com",
        "updates.push.services.mozilla.com",
        "web.push.apple.com",
    }
)
PUSH_SERVICE_SUFFIXES = (
    ".notify.windows.com",
    ".push.apple.com",
    ".push.services.mozilla.com",
)

_EXPO_TOKEN_RE = re.compile(r"^Expo(?:nent)?PushToken\[[A-Za-z0-9_\-]{8,128}\]$")


def is_expo_token(token: str) -> bool:
    return bool(_EXPO_TOKEN_RE.match(token))


def is_allowed_webpush_endpoint(endpoint: str) -> bool:
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or parts.username or parts.password:
        return False
    if port not in (None, 443):
        return False
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return host in PUSH_SERVICE_HOSTS or host.endswith(PUSH_SERVICE_SUFFIXES)
