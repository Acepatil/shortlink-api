from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.db import engine
from app.observability import RequestMiddleware, configure_logging, logger
from app.routes import links, ops

settings = get_settings()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("startup", extra={"fields": {"git_sha": settings.git_sha}})
    yield
    engine.dispose()


app = FastAPI(title="Shortlink API", version="1.0.0", lifespan=lifespan)
app.add_middleware(RequestMiddleware)
app.include_router(ops.router)
# Last, because its /{code} route would shadow the others.
app.include_router(links.router)
