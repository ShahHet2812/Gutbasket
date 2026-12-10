from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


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
