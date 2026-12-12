import json
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .config import ORIGINS
from .models import init
from .routes import accounts, workspace, generation


@asynccontextmanager
async def lifespan(app):
    init()
    yield


app = FastAPI(title="Nexa AI", version="1.0.0", lifespan=lifespan)
log = logging.getLogger("nexa")
log.setLevel(logging.INFO)
if not log.handlers:
    log.addHandler(logging.StreamHandler())
windows = defaultdict(deque)
last_cleanup = 0.0


@app.middleware("http")
async def controls(request: Request, call_next):
    global last_cleanup
    now = time.monotonic()
    if now - last_cleanup > 60:
        for key in list(windows):
            if not windows[key] or windows[key][-1] <= now - 60:
                windows.pop(key, None)
        last_cleanup = now
    ip = request.client.host if request.client else "unknown"
    group = "auth" if request.url.path.startswith("/auth/") else "api"
    window = windows[(ip, group)]
    while window and window[0] <= now - 60:
        window.popleft()
    if len(window) >= (15 if group == "auth" else 150):
        return JSONResponse({"detail": "Too many requests. Retry in one minute."}, 429)
    window.append(now)
    response = await call_next(request)
    log.info(
        json.dumps(
            {
                "method": request.method,
                "status": response.status_code,
                "ms": round((time.monotonic() - now) * 1000),
            }
        )
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(httpx.HTTPError)
async def upstream(request, exc):
    return JSONResponse(
        {"detail": "Model service unavailable. Check backend provider settings."}, 502
    )


from .services.limits import UploadBodyLimit

app.add_middleware(UploadBodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
for router in [accounts.router, workspace.router, generation.router]:
    app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
