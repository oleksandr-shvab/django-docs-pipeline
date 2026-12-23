import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from devdocs_assistant.config import settings
from devdocs_assistant.ingest import IngestReport, doc_area, ingest_jsonl
from devdocs_assistant.models import Base, CodeBlock, Page, Section

FIXTURE_HTML = (Path(__file__).parent / "fixtures" / "mini_page.html").read_text(encoding="utf-8")

URL = "https://docs.djangoproject.com/en/6.1/topics/db/queries/"
OTHER_URL = "https://docs.djangoproject.com/en/6.1/topics/db/queries-copy/"


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(settings.test_database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def make_session(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def write_jsonl(path: Path, rows: list[dict[str, str]]) -> Path:
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    return path


def row(url: str, html: str = FIXTURE_HTML) -> dict[str, str]:
    return {
        "url": url,
        "title": "Making queries",
        "html": html,
        "fetched_at": "2026-12-21T12:00:00+00:00",
    }


@pytest.fixture
def jsonl(tmp_path: Path) -> Path:
    return write_jsonl(tmp_path / "pages.jsonl", [row(URL), row(URL), row(OTHER_URL)])


def run(make_session: sessionmaker[Session], path: Path) -> IngestReport:
    with make_session() as session:
        return ingest_jsonl(path, session)


def test_first_run_inserts_once_and_counts_duplicates(make_session, jsonl):
    report = run(make_session, jsonl)

    assert report == IngestReport(read=3, inserted=1, duplicates=2)


def test_second_run_changes_nothing(make_session, jsonl):
    run(make_session, jsonl)
    report = run(make_session, jsonl)

    assert report == IngestReport(read=3, unchanged=1, duplicates=2)


def test_page_is_stored_with_sections_and_code(make_session, jsonl):
    run(make_session, jsonl)

    with make_session() as session:
        page = session.scalars(select(Page)).one()
        assert (page.url, page.title, page.doc_area) == (URL, "Making queries", "topics/db")
        assert [(s.position, s.anchor) for s in page.sections] == [
            (0, "making-queries"),
            (1, "creating-objects"),
        ]
        [block] = page.sections[1].code_blocks
        assert (block.position, block.language) == (0, "python")


def test_changed_page_is_updated_and_old_sections_are_replaced(make_session, tmp_path):
    run(make_session, write_jsonl(tmp_path / "v1.jsonl", [row(URL)]))

    changed_html = FIXTURE_HTML.replace("Intro   text", "Brand new intro text")
    report = run(make_session, write_jsonl(tmp_path / "v2.jsonl", [row(URL, changed_html)]))

    assert report == IngestReport(read=1, updated=1)
    with make_session() as session:
        assert session.scalar(select(func.count()).select_from(Section)) == 2
        assert session.scalar(select(func.count()).select_from(CodeBlock)) == 1
        first = session.scalars(select(Section).where(Section.position == 0)).one()
        assert first.text == "Brand new intro text about queries."


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://docs.djangoproject.com/en/6.1/topics/db/queries/", "topics/db"),
        ("https://docs.djangoproject.com/en/6.1/topics/db/", "topics/db"),
        ("https://docs.djangoproject.com/en/6.1/ref/models/fields/#null", "ref/models"),
    ],
)
def test_doc_area_takes_first_two_path_segments(url, expected):
    assert doc_area(url) == expected


def test_doc_area_rejects_foreign_url():
    with pytest.raises(ValueError, match="unexpected docs URL"):
        doc_area("https://docs.djangoproject.com/en/5.2/topics/db/")
