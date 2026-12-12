import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import AfterValidator, BaseModel, Field

from app.core.errors import InvalidInputError
from app.utils.clock import as_ist

T = TypeVar("T")

# Stored naive values are IST; API output always carries the +05:30 offset.
ISTDateTime = Annotated[datetime, AfterValidator(as_ist)]


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class PageParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    def build(self, items: list[T], total: int) -> Page[T]:
        pages = (total + self.page_size - 1) // self.page_size
        return Page[T](
            items=items, total=total, page=self.page, page_size=self.page_size, pages=pages
        )


class CursorPage(BaseModel, Generic[T]):
    """Keyset page: pass `next_cursor` back as `cursor` for the following page.
    Stable under inserts, and each page costs an index seek rather than an OFFSET scan."""

    items: list[T]
    total: int
    limit: int
    next_cursor: str | None


class CursorParams(BaseModel):
    cursor: str | None = None
    limit: int = Field(default=25, ge=1, le=100)


def encode_cursor(values: list[Any]) -> str:
    raw = json.dumps([v.isoformat() if isinstance(v, datetime) else v for v in values])
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(cursor: str, kinds: tuple[type, ...]) -> list[Any]:
    """Decode and type-check a cursor; `kinds` gives the expected type of each value."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        values = json.loads(base64.urlsafe_b64decode(padded.encode()))
        if not isinstance(values, list) or len(values) != len(kinds):
            raise ValueError
        out: list[Any] = []
        for value, kind in zip(values, kinds, strict=True):
            if kind is datetime:
                out.append(datetime.fromisoformat(value))
            elif isinstance(value, kind):
                out.append(value)
            else:
                raise ValueError
        return out
    except (ValueError, TypeError, binascii.Error, json.JSONDecodeError) as exc:
        raise InvalidInputError("Invalid or expired page cursor. Reload the list.") from exc
