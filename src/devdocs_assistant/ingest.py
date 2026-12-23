"""Загрузка data/raw/pages.jsonl в Postgres: идемпотентно и с дедупликацией.

Запуск: uv run python -m devdocs_assistant.ingest data/raw/pages.jsonl
"""

import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from devdocs_assistant.cleaning import content_hash, word_count
from devdocs_assistant.db import SessionLocal
from devdocs_assistant.models import CodeBlock, Page, Section
from devdocs_assistant.parsing import ParsedPage, ParsedSection, parse_page

DOCS_PATH_PREFIX = "/en/6.1/"

Outcome = Literal["inserted", "updated", "unchanged", "duplicates"]


@dataclass
class IngestReport:
    read: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    duplicates: int = 0

    def count(self, outcome: Outcome) -> None:
        setattr(self, outcome, getattr(self, outcome) + 1)


def ingest_jsonl(path: Path, session: Session) -> IngestReport:
    report = IngestReport()
    seen_urls: set[str] = set()

    with path.open(encoding="utf-8") as lines:
        for line in lines:
            if not line.strip():
                continue
            row = json.loads(line)
            report.read += 1

            if row["url"] in seen_urls:
                report.count("duplicates")
                continue
            seen_urls.add(row["url"])

            with session.begin():
                report.count(_ingest_row(row, session))

    return report


def _ingest_row(row: dict[str, Any], session: Session) -> Outcome:
    url: str = row["url"]
    parsed = parse_page(row["html"])
    page_hash = content_hash(_page_text(parsed))

    existing = session.scalar(select(Page).where(Page.url == url))
    if existing is not None and existing.content_hash == page_hash:
        return "unchanged"

    same_text_elsewhere = session.scalar(
        select(Page.id).where(Page.content_hash == page_hash, Page.url != url)
    )
    if same_text_elsewhere is not None:
        return "duplicates"

    sections = [_to_section(parsed_section) for parsed_section in parsed.sections]
    fields = {
        "title": parsed.title,
        "doc_area": doc_area(url),
        "content_hash": page_hash,
        "word_count": sum(section.word_count for section in sections),
        "fetched_at": datetime.fromisoformat(row["fetched_at"]),
    }

    if existing is None:
        session.add(Page(url=url, sections=sections, **fields))
        return "inserted"

    for name, value in fields.items():
        setattr(existing, name, value)

    existing.sections.clear()
    session.flush()
    existing.sections = sections
    return "updated"


def doc_area(url: str) -> str:
    """'https://…/en/6.1/topics/db/queries/' -> 'topics/db'."""
    path = urlparse(url).path
    if not path.startswith(DOCS_PATH_PREFIX):
        raise ValueError(f"unexpected docs URL: {url}")

    segments = [part for part in path.removeprefix(DOCS_PATH_PREFIX).split("/") if part]
    return "/".join(segments[:2])


def _page_text(parsed: ParsedPage) -> str:
    parts: list[str] = []
    for section in parsed.sections:
        parts.append(section.heading)
        parts.append(section.text)
        parts.extend(block.code for block in section.code_blocks)
    return "\n\n".join(parts)


def _to_section(parsed: ParsedSection) -> Section:
    return Section(
        position=parsed.position,
        level=parsed.level,
        heading=parsed.heading,
        anchor=parsed.anchor,
        text=parsed.text,
        word_count=word_count(parsed.text),
        code_blocks=[
            CodeBlock(position=block.position, language=block.language, code=block.code)
            for block in parsed.code_blocks
        ],
    )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m devdocs_assistant.ingest PATH_TO_JSONL")

    with SessionLocal() as session:
        report = ingest_jsonl(Path(sys.argv[1]), session)

    print(
        f"read {report.read}, inserted {report.inserted}, updated {report.updated}, "
        f"unchanged {report.unchanged}, duplicates {report.duplicates}"
    )


if __name__ == "__main__":
    main()
