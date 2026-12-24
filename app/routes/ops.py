"""Health, version and metrics endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db import DbSession
from app.observability import logger
from app.security import require_token

router = APIRouter(tags=["ops"])


@router.get("/health/live")
def live() -> dict[str, str]:
    """The process is up. Does not touch the database."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready(session: DbSession) -> dict[str, str]:
    """The service can do useful work, so it is safe to send it traffic."""
    try:
        session.execute(text("SELECT 1 FROM links LIMIT 1"))
    except SQLAlchemyError as exc:
        logger.warning("readiness check failed", exc_info=exc)
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ok"}


@router.get("/version")
def version() -> dict[str, str]:
    """The commit this container was built from. The deploy job checks this."""
    return {"git_sha": get_settings().git_sha}


@router.get("/metrics", dependencies=[Depends(require_token)])
def metrics() -> Response:
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
