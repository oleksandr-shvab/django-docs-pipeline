from typing import Annotated

from pydantic import BaseModel, Field


class PageFilterParams(BaseModel):
    """Query-параметры GET /pages одной моделью: ?doc_area=&q=&limit=&offset="""

    doc_area: Annotated[str | None, Field(description="topics/db или ref/models")] = None
    q: Annotated[
        str | None,
        Field(min_length=2, max_length=200, description="ищет в заголовке и тексте секций"),
    ] = None
    limit: Annotated[int, Field(ge=1, le=100)] = 20
    offset: Annotated[int, Field(ge=0)] = 0
