from starlette.responses import JSONResponse


class UploadBodyLimit:
    """Bound multipart bytes before Starlette creates a spooled upload."""

    def __init__(self, app, maximum=4 * 1024**2 + 65536):
        self.app = app
        self.maximum = maximum

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or not scope["path"].endswith("/documents")
            or scope["method"] != "POST"
        ):
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            part = message.get("body", b"")
            if len(body) + len(part) > self.maximum:
                response = JSONResponse(
                    {"detail": "File exceeds the 4 MiB upload limit."}, 413
                )
                return await response(scope, receive, send)
            body.extend(part)
            if not message.get("more_body"):
                break
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        return await self.app(scope, replay, send)
