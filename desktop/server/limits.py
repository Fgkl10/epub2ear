"""Refuses a request before its body fills the disk (D-066).

FastAPI reads a whole upload into a temporary file before it runs any dependency or route. So this is middleware: it
checks the pairing first, then the size, as the body arrives.
"""
from __future__ import annotations

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .api import PREFIX, service_error
from .auth import require_pairing
from .errors import NotPaired, ServiceError, TooLarge

MB = 1024 * 1024


class BodyLimit:
    """For the API's requests. max_mb counts the whole body: the file and the few hundred bytes of form around it."""

    def __init__(self, app: ASGIApp, max_mb: int) -> None:
        self.app = app
        self.max_mb = max_mb

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(PREFIX + "/"):
            await self.app(scope, receive, send)
            return
        request = Request(scope)

        async def refuse(error: ServiceError) -> None:
            await (await service_error(request, error))(scope, receive, send)

        try:
            require_pairing(request)
        except NotPaired as e:
            await refuse(e)
            return
        limit = self.max_mb * MB
        too_large = TooLarge(f"The upload is too large: the limit is {self.max_mb} MB. To change it, start the server "
                             "with --max-upload-mb.")
        length = request.headers.get("content-length", "")
        if length.isdecimal() and int(length) > limit:
            await refuse(too_large)
            return

        size, over, started = 0, False, False

        async def counted() -> Message:  # a chunked body has no Content-Length
            nonlocal size, over
            message = await receive()
            size += len(message.get("body", b""))
            if size > limit:
                over = True
                raise too_large  # the form parser closes (deletes) its temporary files
            return message

        async def unless_over(message: Message) -> None:
            nonlocal started
            if over and not started:
                return  # FastAPI's own answer to the failed read, a 400: refuse() answers instead
            started = True
            await send(message)

        try:
            await self.app(scope, counted, unless_over)
        except TooLarge:
            if started:
                raise
        if over and not started:
            await refuse(too_large)
