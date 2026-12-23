from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Stats(BaseModel):
    pages: int
    sections: int
    code_blocks: int
    code_blocks_by_language: dict[str, int]


class PageSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    title: str
    doc_area: str
    word_count: int


class CodeBlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    language: str
    code: str


class SectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    level: int
    heading: str
    anchor: str
    text: str
    word_count: int
    code_blocks: list[CodeBlockOut]


class PageDetail(PageSummary):
    fetched_at: datetime
    sections: list[SectionOut]
