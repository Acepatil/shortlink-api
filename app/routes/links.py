"""Create, inspect, delete and follow short links."""

import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.db import DbSession, Link
from app.schemas import LinkCreate, LinkOut
from app.security import require_token

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 7

router = APIRouter(tags=["links"])


def generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def to_out(link: Link, request: Request) -> LinkOut:
    base = (get_settings().public_url or str(request.base_url)).rstrip("/")
    return LinkOut(
        code=link.code,
        short_url=f"{base}/{link.code}",
        target_url=link.target_url,
        clicks=link.clicks,
        created_at=link.created_at,
    )


@router.post("/api/links", status_code=201, dependencies=[Depends(require_token)])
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


@router.get("/api/links/{code}", dependencies=[Depends(require_token)])
def read_link(code: str, request: Request, session: DbSession) -> LinkOut:
    link = session.get(Link, code)
    if link is None:
        raise HTTPException(404, "Link not found")
    return to_out(link, request)


@router.delete("/api/links/{code}", status_code=204, dependencies=[Depends(require_token)])
def delete_link(code: str, session: DbSession) -> None:
    result = session.execute(delete(Link).where(Link.code == code))
    session.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Link not found")


# This matches any single-segment path, so main.py must include this router last.
@router.get("/{code}", status_code=307, response_class=RedirectResponse)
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
