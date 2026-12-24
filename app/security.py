import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

bearer = HTTPBearer(auto_error=False)


def require_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    supplied = credentials.credentials if credentials else ""
    # Constant-time comparison, so response timing does not leak the token.
    if not secrets.compare_digest(supplied.encode(), get_settings().api_token.encode()):
        raise HTTPException(401, "Missing or invalid token", {"WWW-Authenticate": "Bearer"})
