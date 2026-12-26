"""Pairing token for /api/v1 (D-037).

The server listens on every interface, so anyone who can reach the PC (the local network, or a ZeroTier network)
could otherwise list, download, upload and delete books. A random token is made once and kept in the data folder;
the QR code on the PC carries it. Requests from the PC itself (loopback) need none, so the page on the PC just works.
A request passes with `Authorization: Bearer <token>`. A browser can't send a header with what it loads by itself
(<audio src>, <img src>, download links), so for those files only, a cookie passes too (D-067). The token is never
read from a URL: those end up in histories, logs and other apps.
"""
from __future__ import annotations

import ipaddress
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Request, Response

from ..paths import DataPaths
from .errors import NotPaired

TOKEN_FILE = "server-token"
PAIR_MESSAGE = "Pair this device: scan the QR code shown on the PC"
COOKIE = "epub2ear-token"
# What a browser loads by itself. Nothing else may accept the cookie: a browser also sends it without being asked to.
COOKIE_PATHS = re.compile(r"/api/v1/(books/[^/]+/(files/[^/]+|download)|drafts/[^/]+/std\.epub|voices/[^/]+/sample)")


class TokenStore:
    """The server's pairing token, made on first use and kept in <data>/server-token."""

    def __init__(self, paths: DataPaths) -> None:
        self.path: Path = paths.root / TOKEN_FILE
        self._token = ""

    def token(self, new: bool = False) -> str:
        """new=True replaces the token, which unpairs every device."""
        if self._token and not new:
            return self._token
        value = "" if new else (self.path.read_text(encoding="utf-8").strip() if self.path.exists() else "")
        if not value:
            value = secrets.token_urlsafe(24)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(value, encoding="utf-8")
            os.replace(tmp, self.path)
        self._token = value
        return value


LOCAL_NAMES = {"localhost", "127.0.0.1", "::1"}
TEST_NAME = "testserver"  # the Host that Starlette's TestClient sends


def is_local(request: Request) -> bool:
    """A request from the PC's own page: a loopback client, *and* a Host and Origin that name this PC.
    The client address alone isn't enough: any web page the PC's browser opens can make the browser send requests to
    localhost (a cross-site POST), or point its own domain at 127.0.0.1 (DNS rebinding) and read /info's token.
    Those carry a foreign Origin or Host. "testclient" is the TestClient, standing in for the PC's browser."""
    client = request.client.host if request.client else ""
    try:
        loopback = client == "testclient" or ipaddress.ip_address(client).is_loopback
    except ValueError:
        loopback = client == "localhost"
    names = LOCAL_NAMES | ({TEST_NAME} if client == "testclient" else set())
    if not loopback or request.url.hostname not in names:
        return False
    origin = request.headers.get("origin")
    return origin is None or urlsplit(origin).hostname in names


def supplied_token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip()
    if request.method in ("GET", "HEAD") and COOKIE_PATHS.fullmatch(request.scope["path"]):
        return request.cookies.get(COOKIE, "")
    return ""


def set_cookie(response: Response, token: str) -> None:
    """Until the browser closes: the page asks for it again each time it loads. Page scripts can't read it, and other
    sites can't make the browser send it. Not `secure`: the server speaks plain HTTP (D-066), and a browser would
    never send it."""
    response.set_cookie(COOKIE, token, path="/api/v1", httponly=True, samesite="strict")


def require_pairing(request: Request) -> None:
    """FastAPI dependency on every /api/v1 route."""
    if is_local(request):
        return
    given = supplied_token(request)
    tokens: TokenStore = request.app.state.ctx.tokens  # not context.get_context: context.py imports this module
    if given and secrets.compare_digest(given.encode(), tokens.token().encode()):
        return
    raise NotPaired(PAIR_MESSAGE)
