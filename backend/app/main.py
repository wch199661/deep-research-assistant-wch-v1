import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_files import router as files_router
from app.api.routes_search import router as search_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.rate_limiter import SimpleRateLimiter

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Deep Research Academic Assistant API",
    version="0.2.0",
    description="Low-cost academic deep-search backend for individual developers.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

rate_limiter = SimpleRateLimiter(limit=settings.request_limit_per_minute, window_seconds=60)


@app.middleware("http")
async def apply_rate_limit(request: Request, call_next):
    if request.url.path == "/health":
        return await call_next(request)

    client_host = request.client.host if request.client else "unknown"
    allowed, retry_after = rate_limiter.is_allowed(client_host)
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too Many Requests"},
            headers={"Retry-After": str(retry_after)},
        )

    return await call_next(request)


app.include_router(search_router, prefix="/api", tags=["search"])
app.include_router(files_router, prefix="/api", tags=["files"])


@app.get("/health")
def health_check() -> dict[str, str]:
    logger.debug("Health check")
    return {"status": "ok"}
