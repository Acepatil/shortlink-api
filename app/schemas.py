from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl, field_validator

# Aliases that would be shadowed by the service's own routes.
RESERVED = {"api", "docs", "health", "metrics", "redoc", "version"}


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
