"""Bound JSON requests before parsing; never reflect personal input on validation errors."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY_BYTES = 512 * 1024
TOO_LARGE = "Dane przekraczają limit 512 KiB."
CSP = (
    "default-src 'self'; script-src 'self'; script-src-attr 'none'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic's input, message, context and location can contain user input,
    # including a submitted field name. Report only fixed, public source labels.
    locations = {error['loc'][0] for error in exc.errors() if error.get('loc')}
    sources = [source for source in ('body', 'query', 'path', 'header', 'cookie') if source in locations]
    return JSONResponse({"detail": [
        {"loc": [source], "type": "validation_error", "msg": "Nieprawidłowe dane wejściowe."}
        for source in (sources or ['request'])
    ]}, status_code=422)


class PrivacyMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        # Resolve this before mounting /static, which changes root_path.
        path = scope.get('path', '')
        root = scope.get('root_path', '').rstrip('/')
        if root and (path == root or path.startswith(root + '/')):
            path = path[len(root):]
        default_docs = path in {'/docs', '/docs/oauth2-redirect', '/redoc'}

        async def send_private(message: Message) -> None:
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)
                headers['Cache-Control'] = 'no-store'
                headers['X-Content-Type-Options'] = 'nosniff'
                headers['Referrer-Policy'] = 'no-referrer'
                headers['X-Frame-Options'] = 'DENY'
                headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
                # Self-hosted app, including direct access to /static/index.html.
                # The optional, built-in API documentation has its own resources.
                if not default_docs:
                    headers['Content-Security-Policy'] = CSP
            await send(message)

        if scope['method'] not in {'POST', 'PUT', 'PATCH'}:
            await self.app(scope, receive, send_private)
            return

        async def reject(status: int, detail: str) -> None:
            await JSONResponse({'detail': detail}, status_code=status)(scope, receive, send_private)

        # Short-circuit declared lengths without parsing an unbounded integer.
        for name, value in scope.get('headers', []):
            if name.lower() != b'content-length':
                continue
            if not value.isdigit():
                await reject(400, 'Nieprawidłowy rozmiar danych.')
                return
            digits = value.lstrip(b'0')
            if len(digits) > len(str(MAX_BODY_BYTES)) or int(digits or b'0') > MAX_BODY_BYTES:
                await reject(413, TOO_LARGE)
                return

        # ASGI has already removed HTTP chunk framing. Verify the actual bytes
        # even without a length header. None reach FastAPI until the check passes.
        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            chunk = message.get('body', b'')
            if len(chunk) > MAX_BODY_BYTES - len(body):
                await reject(413, TOO_LARGE)
                return
            body.extend(chunk)
            if not message.get('more_body', False):
                break

        packet = {'type': 'http.request', 'body': bytes(body), 'more_body': False}
        del body

        async def replay() -> Message:
            nonlocal packet
            if packet:
                first, packet = packet, {}
                return first
            return await receive()

        await self.app(scope, replay, send_private)
