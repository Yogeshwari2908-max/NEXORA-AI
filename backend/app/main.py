import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import ai, analytics, auth, bookmarks, collections, documents, knowledge, search
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.core.rate_limit import enforce_api_rate_limit

settings = get_settings()
configure_logging(debug=settings.DEBUG)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    logger.info("MindVault AI backend started (env=%s)", settings.APP_ENV)
    yield
    logger.info("MindVault AI backend shutting down")


app = FastAPI(
    title="MindVault AI API",
    description="Intelligent Personal Knowledge Management Platform — Your Knowledge. Connected. Understood.",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(enforce_api_rate_limit)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal error occurred."},
    )


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "database": "postgresql" if settings.is_postgres else "sqlite",
    }


app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(collections.router)
app.include_router(bookmarks.router)
app.include_router(search.router)
app.include_router(knowledge.router)
app.include_router(ai.router)
app.include_router(analytics.router)
