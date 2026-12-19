"""Who may use the local API (#193). It listens on 127.0.0.1 only, but that is not enough:

- **DNS rebinding.** A page of another site whose name is made to resolve to 127.0.0.1 is of the same origin for the browser, and could read
  every answer — the settings file with the password of TRAPPER among them. Its requests say the name of that site in their ``Host`` header:
  only those that say a name of this computer (``allowed_hosts``) are answered; the rest get a 400.
- **Other processes and users of the computer.** When the app is started (``web.app_entry``) it makes a token, and opens the browser at
  ``/?token=…``: that first load is answered with a cookie (``HttpOnly``, ``SameSite=Strict``) and sent on to the address without the token, so
  it stays neither in the history nor in the address bar. From then on the API answers only who has the cookie — a cookie, and not a header,
  because the images and the downloads are reached through links the page does not fetch itself. ``/api/health`` stays open, so the page can
  tell that the server is down. With no token (``wucli`` in development, the tests) the cookie is not asked for.
- **Other pages of this computer.** A browser sends the cookie to every port of 127.0.0.1 (cookies are not scoped to a port), so a page of another
  local service is of the same site as this one and could ask the API to change something: what changes something (not ``GET``, ``HEAD`` or
  ``OPTIONS``) is answered only when ``Sec-Fetch-Site`` says it is of this origin (a 403, ``not-same-origin``). The description of the API and its
  pages (``/openapi.json``, ``/docs``, ``/redoc``) ask for the cookie too.
"""
from __future__ import annotations

import logging
import re
import secrets
from collections.abc import Callable, Iterable
from urllib.parse import quote

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import HTTPConnection, Request
from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from wildintel_uploader.entrypoints.api import problems

# what is answered without the cookie: whether the server is up
OPEN_PATHS = frozenset({"/api/health"})
# what asks for the cookie besides /api/…: the description of the API and its interactive pages
GUARDED_PATHS = frozenset({"/openapi.json", "/redoc", "/docs"})
GUARDED_PREFIXES = ("/api/", "/docs/", "/redoc/")
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
NOT_SAME_ORIGIN_DETAIL = "A request of another origin is not answered."
NOT_OPENED_BY_THE_APP_DETAIL = ("This page was not opened by the app. Close it and open the app again, or open the address the app printed when it "
                                "started.")
WRONG_HOST_DETAIL = "Invalid host header."

_token: str | None = None


def use_token(token: str | None) -> None:
    """Says the token the API asks for, from now on.

    Args:
        token: The token; None for none, and the cookie is not asked for.
    """
    global _token
    _token = token


def new_token() -> str:
    """A token, made at random.

    Returns:
        43 characters that can go in an address.
    """
    return secrets.token_urlsafe(32)


def current_token() -> str | None:
    """Returns:
        The token the API asks for, or None.
    """
    return _token


def host_of(header: str) -> str:
    """The name of a ``Host`` header, without its port.

    Args:
        header: The header: ``localhost:8769``, ``[::1]:8769``…

    Returns:
        The name, in lower case.

    Examples:
        >>> host_of("LocalHost:8769"), host_of("[::1]:8769"), host_of("127.0.0.1")
        ('localhost', '[::1]', '127.0.0.1')
    """
    header = header.strip().lower()
    if header.startswith("["):
        end = header.find("]")
        return header[:end + 1] if end != -1 else header
    return header.rsplit(":", 1)[0] if header.count(":") == 1 else header


def same(given: str, expected: str) -> bool:
    """Whether two secrets are the same, in constant time and whatever characters ``given`` has.

    Args:
        given: What a request carries.
        expected: The secret.

    Returns:
        Whether they are the same: a ``given`` with a character that is not ASCII is not, and is not an error.

    Examples:
        >>> same("abc", "abc"), same("abd", "abc"), same("ñ", "abc")
        (True, False, False)
    """
    return secrets.compare_digest(given.encode(), expected.encode())


def cookie_name(port: int | None) -> str:
    """The name of the cookie, with the port: two instances of the app on two ports keep a cookie each.

    Args:
        port: The port the app listens on.

    Returns:
        The name.

    Examples:
        >>> cookie_name(8769)
        'wildintel_uploader_access_8769'
    """
    return f"wildintel_uploader_access_{port or 0}"


def _same_origin_only(send: Send) -> Send:
    """``send``, adding ``Cross-Origin-Resource-Policy: same-origin`` to the answer."""
    async def with_policy(message: Message) -> None:
        if message["type"] == "http.response.start":
            MutableHeaders(scope=message)["Cross-Origin-Resource-Policy"] = "same-origin"
        await send(message)
    return with_policy


class LocalAccess:
    """The ASGI middleware that answers only this computer's names and, with a token, only who has its cookie.

    Args:
        app: The app.
        allowed_hosts: The names a request may say in its ``Host``.
        token: Gives the token, asked at each request; None for none.
    """

    def __init__(self, app: ASGIApp, allowed_hosts: Iterable[str], token: Callable[[], str | None] = current_token):
        self.app = app
        self.allowed_hosts = frozenset(host_of(h) for h in allowed_hosts)      # the same form as the host of a request
        self.token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        websocket = scope["type"] == "websocket"
        if not websocket:
            send = _same_origin_only(send)
        if host_of(Headers(scope=scope).get("host", "")) not in self.allowed_hosts:
            await (WebSocketClose(1008) if websocket else problems.answer(problems.problem(400, kind=problems.WRONG_HOST, detail=WRONG_HOST_DETAIL, instance=scope.get("path"))))(scope, receive, send)
            return
        token = self.token()
        if token is None:
            await self.app(scope, receive, send)
            return
        name = cookie_name((scope.get("server") or (None, None))[1])
        if websocket:       # no route of the app is one, but whatever is added asks for the cookie too
            if not same(HTTPConnection(scope).cookies.get(name, ""), token):
                await WebSocketClose(1008)(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        given = request.query_params.get("token")
        if given is not None and request.method == "GET" and same(given, token):
            # the first load: the cookie, and the same address without the token
            query = request.url.remove_query_params("token").query
            target = scope["raw_path"].decode("ascii", "replace") if scope.get("raw_path") else quote(scope["path"])
            answer = RedirectResponse(target + (f"?{query}" if query else ""), status_code=303)
            answer.set_cookie(name, token, httponly=True, samesite="strict", path="/")
            await answer(scope, receive, send)
            return
        path = scope["path"]
        root = scope.get("root_path") or ""
        if root and path.startswith(root):          # what an ASGI server puts before the path when the app lives under a prefix
            path = path[len(root):]
        path = path.rstrip("/") or "/"
        guarded = (path.startswith(GUARDED_PREFIXES) or path in GUARDED_PATHS or path == "/api") and path not in OPEN_PATHS
        if guarded and request.method not in SAFE_METHODS and request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
            # a page of another port of 127.0.0.1 is of the same site, so it carries the cookie: what changes something must be of this origin
            await problems.answer(problems.problem(403, kind=problems.NOT_SAME_ORIGIN, detail=NOT_SAME_ORIGIN_DETAIL, instance=path))(scope, receive, send)
            return
        if guarded and not same(request.cookies.get(name, ""), token):
            await problems.answer(problems.problem(401, kind=problems.NOT_OPENED_BY_THE_APP, detail=NOT_OPENED_BY_THE_APP_DETAIL, instance=path))(scope, receive, send)
            return
        await self.app(scope, receive, send)


class HideToken(logging.Filter):
    """Hides the token in what the log writes (the address of the first load, in uvicorn's access log)."""

    _TOKEN = re.compile(r"(token=)[^\s&\"']+")

    def filter(self, record: logging.LogRecord) -> bool:
        """Args:
            record: What is written.

        Returns:
            True: the record is written, the token hidden.
        """
        hide = lambda a: self._TOKEN.sub(r"\1…", a) if isinstance(a, str) else a  # noqa: E731
        if isinstance(record.args, tuple):
            record.args = tuple(hide(a) for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: hide(v) for k, v in record.args.items()}
        record.msg = self._TOKEN.sub(r"\1…", str(record.msg))
        return True
