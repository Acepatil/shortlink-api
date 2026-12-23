import secrets
import string
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field, HttpUrl, field_validator
from sqlalchemy import delete, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Link, engine, get_session
from app.observability import RequestMiddleware, configure_logging, logger

settings = get_settings()
configure_logging(settings.log_level)

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 7
# Aliases that would be shadowed by the service's own routes.
RESERVED = {"api", "docs", "health", "metrics", "redoc", "version"}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("startup", extra={"fields": {"git_sha": settings.git_sha}})
    yield
    engine.dispose()


app = FastAPI(title="Shortlink API", version="1.0.0", lifespan=lifespan)
app.add_middleware(RequestMiddleware)

DbSession = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)


def require_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    supplied = credentials.credentials if credentials else ""
    # Constant-time comparison, so response timing does not leak the token.
    if not secrets.compare_digest(supplied.encode(), settings.api_token.encode()):
        raise HTTPException(401, "Missing or invalid token", {"WWW-Authenticate": "Bearer"})


class LinkCreate(BaseModel):
    url: HttpUrl
    alias: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{4,32}$")

    @field_validator("alias")
    @classmethod
    def not_reserved(cls, value: str | None) -> str | None:
        if value and value.lower() in RESERVED:
            raise ValueError("alias is reserved")
        return value


class LinkOut(BaseModel):
    code: str
    short_url: str
    target_url: str
    clicks: int
    created_at: datetime


def to_out(link: Link, request: Request) -> LinkOut:
    base = (settings.public_url or str(request.base_url)).rstrip("/")
    return LinkOut(
        code=link.code,
        short_url=f"{base}/{link.code}",
        target_url=link.target_url,
        clicks=link.clicks,
        created_at=link.created_at,
    )


def generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


# --- Operations -----------------------------------------------------------------------


@app.get("/health/live", tags=["ops"])
def live() -> dict[str, str]:
    """The process is up. Does not touch the database."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["ops"])
def ready(session: DbSession) -> dict[str, str]:
    """The service can do useful work, so it is safe to send it traffic."""
    try:
        session.execute(text("SELECT 1 FROM links LIMIT 1"))
    except SQLAlchemyError as exc:
        logger.warning("readiness check failed", exc_info=exc)
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ok"}


@app.get("/version", tags=["ops"])
def version() -> dict[str, str]:
    """The commit this container was built from. The deploy job checks this."""
    return {"git_sha": settings.git_sha}


@app.get("/metrics", tags=["ops"], dependencies=[Depends(require_token)])
def metrics() -> Response:
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


# --- Links ----------------------------------------------------------------------------


@app.post("/api/links", status_code=201, tags=["links"], dependencies=[Depends(require_token)])
def create_link(body: LinkCreate, request: Request, session: DbSession) -> LinkOut:
    # A generated code can collide, so retry a few times. A taken alias is a conflict.
    for _ in range(1 if body.alias else 5):
        link = Link(code=body.alias or generate_code(), target_url=str(body.url))
        session.add(link)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            continue
        session.refresh(link)
        return to_out(link, request)
    if body.alias:
        raise HTTPException(409, "Alias already in use")
    raise HTTPException(503, "Could not allocate a code, try again")


@app.get("/api/links/{code}", tags=["links"], dependencies=[Depends(require_token)])
def read_link(code: str, request: Request, session: DbSession) -> LinkOut:
    link = session.get(Link, code)
    if link is None:
        raise HTTPException(404, "Link not found")
    return to_out(link, request)


@app.delete(
    "/api/links/{code}", status_code=204, tags=["links"], dependencies=[Depends(require_token)]
)
def delete_link(code: str, session: DbSession) -> None:
    result = session.execute(delete(Link).where(Link.code == code))
    session.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Link not found")


# Registered last so it cannot shadow the routes above.
@app.get("/{code}", status_code=307, tags=["links"], response_class=RedirectResponse)
def follow_link(code: str, session: DbSession) -> RedirectResponse:
    # Count and look up in one statement, so concurrent clicks are never lost.
    target = session.scalar(
        update(Link)
        .where(Link.code == code)
        .values(clicks=Link.clicks + 1)
        .returning(Link.target_url)
    )
    session.commit()
    if target is None:
        raise HTTPException(404, "Link not found")
    return RedirectResponse(target, status_code=307, headers={"Cache-Control": "no-store"})
