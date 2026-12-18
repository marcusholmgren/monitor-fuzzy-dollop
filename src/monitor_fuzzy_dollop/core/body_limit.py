from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class _BodyTooLarge(Exception):
    pass


class MaxBodySizeMiddleware:
    """Rejects HTTP requests whose body exceeds ``max_bytes`` with 413.

    ``path_limits`` maps exact request paths to their own limit (for example a
    larger one for file uploads); every other path uses ``max_bytes``.

    Checks the Content-Length header up front, and also counts streamed bytes
    so chunked requests without a Content-Length cannot bypass the limit.
    """

    def __init__(
        self, app: ASGIApp, max_bytes: int, path_limits: dict[str, int] | None = None
    ) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.path_limits = path_limits or {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        limit = self.path_limits.get(scope.get("path", ""), self.max_bytes)

        for name, value in scope.get("headers", []):
            if name == b"content-length":
                try:
                    too_large = int(value) > limit
                except ValueError:
                    too_large = False
                if too_large:
                    await self._reject(scope, receive, send, limit)
                    return
                break

        received = 0
        exceeded = False
        client_response_started = False

        async def limited_receive() -> Message:
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    raise _BodyTooLarge
            return message

        async def guarded_send(message: Message) -> None:
            nonlocal client_response_started
            # Frameworks may catch the exception raised while reading the body
            # and answer with their own error (FastAPI sends 400). Drop that
            # response; a 413 is sent below instead.
            if exceeded and not client_response_started:
                return
            if message["type"] == "http.response.start":
                client_response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except _BodyTooLarge:
            if client_response_started:
                raise
        if exceeded and not client_response_started:
            await self._reject(scope, receive, send, limit)

    async def _reject(self, scope: Scope, receive: Receive, send: Send, limit: int) -> None:
        response = JSONResponse(
            status_code=413,
            content={
                "error": "RequestTooLarge",
                "message": f"Request body exceeds {limit} bytes.",
            },
        )
        await response(scope, receive, send)
