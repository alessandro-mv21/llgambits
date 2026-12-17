"""The host check: the server answers only to the names it is given.

A hostile DNS name can point at `127.0.0.1` (DNS rebinding): the page of that
name is then the same origin as the studio for the browser, so it may read the
answers and send any request. Such requests carry the hostile name in their
`Host` header, so the server refuses every request whose `Host` is not one it
was told to answer to. The studio has no login: this is what keeps a rebound
page out of the projects on disk.

It is not what stops a page of another site from writing blindly (a form or a
`fetch` with `mode: "no-cors"` to `http://localhost:8765` carries the right
`Host`): there the writes are stopped by their bodies, which the routes accept
only as `application/json` (FastAPI refuses a JSON body of another content
type), a type that a cross-site page cannot send without a preflight that the
server does not grant. The one exception is the upload of an image
(`src.studio.routes.assets`), accepted only as `image/png`, `image/jpeg` or
`image/webp`, which need a preflight just the same.
"""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from src.studio.config import Settings
from src.studio.errors import error_response

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
"""The names of the local machine, always answered to."""

WILDCARD_HOSTS = ("0.0.0.0", "::")
"""Listening addresses that stand for every interface, not for a name a client
could use."""


def host_name(header: str) -> str:
    """Extracts the name from a `Host` header.

    Args:
        header: The header's value: a name or an address, with an optional
            port; an IPv6 address is in brackets (`[::1]:8765`).

    Returns:
        The name in lower case, without port and brackets (`::1`).
    """
    if header.startswith("["):
        name = header[1:].partition("]")[0]
    else:
        name = header.partition(":")[0]
    return name.lower()


def allowed_hosts(settings: Settings) -> frozenset[str]:
    """Lists the names the server answers to.

    Args:
        settings: The server's settings.

    Returns:
        The local names, the address the server listens on (unless it is a
        wildcard) and `settings.allowed_hosts`, in lower case.
    """
    names = [*LOCAL_HOSTS, *settings.allowed_hosts]
    if settings.host not in WILDCARD_HOSTS:
        names.append(settings.host)
    return frozenset(name.lower() for name in names)


class HostCheck:
    """ASGI middleware that answers 400 to a request for an unknown host."""

    def __init__(self, app: ASGIApp, allowed: frozenset[str]) -> None:
        """Wraps an application.

        Args:
            app: The application that answers the requests that pass.
            allowed: The names to answer to, as given by `allowed_hosts`.
        """
        self.app = app
        self.allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Passes the request on, or refuses it in the error shape."""
        if scope["type"] == "http":
            host = host_name(Headers(scope=scope).get("host", ""))
            if host not in self.allowed:
                response = error_response(
                    f"This server does not answer to {host}", status=400
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
