from datetime import UTC, datetime

from sqlalchemy import event

from devdocs_assistant.models import CodeBlock, Page, Section

BASE = "https://docs.djangoproject.com/en/6.1/"


def add_page(session, slug: str, title: str, doc_area: str, text: str = "Some text.") -> Page:
    page = Page(
        url=f"{BASE}{doc_area}/{slug}/",
        title=title,
        doc_area=doc_area,
        content_hash=f"{slug:0>64}"[-64:],  # уникальный для каждой страницы
        word_count=len(text.split()),
        fetched_at=datetime.now(UTC),
        sections=[
            Section(
                position=0,
                level=1,
                heading=title,
                anchor=slug,
                text=text,
                word_count=len(text.split()),
            )
        ],
    )
    session.add(page)
    session.commit()
    return page


def test_empty_database_returns_no_pages(client):
    response = client.get("/pages")

    assert response.status_code == 200
    assert response.json() == {"total": 0, "limit": 20, "offset": 0, "items": []}


def test_page_is_listed_with_summary_fields_only(client, session):
    page = add_page(session, "queries", "Making queries", "topics/db")

    response = client.get("/pages")

    assert response.json() == {
        "total": 1,
        "limit": 20,
        "offset": 0,
        "items": [
            {
                "id": page.id,
                "url": f"{BASE}topics/db/queries/",
                "title": "Making queries",
                "doc_area": "topics/db",
                "word_count": 2,
            }
        ],
    }


def test_filter_by_doc_area(client, session):
    add_page(session, "queries", "Making queries", "topics/db")
    add_page(session, "fields", "Model field reference", "ref/models")

    response = client.get("/pages", params={"doc_area": "ref/models"})

    assert response.json()["total"] == 1
    assert [p["title"] for p in response.json()["items"]] == ["Model field reference"]


def test_q_finds_by_title_case_insensitive(client, session):
    add_page(session, "queries", "Making queries", "topics/db")
    add_page(session, "fields", "Model field reference", "ref/models")

    response = client.get("/pages", params={"q": "QUERIES"})

    assert [p["title"] for p in response.json()["items"]] == ["Making queries"]


def test_q_finds_by_section_text(client, session):
    add_page(session, "queries", "Making queries", "topics/db", text="Use select_related here.")
    add_page(session, "fields", "Model field reference", "ref/models")

    response = client.get("/pages", params={"q": "select_related"})

    assert [p["title"] for p in response.json()["items"]] == ["Making queries"]


def test_q_treats_percent_and_underscore_literally(client, session):
    add_page(session, "queries", "Making queries", "topics/db", text="Discount 50% off.")
    add_page(session, "fields", "Model field reference", "ref/models", text="Discount 50 off.")

    # Без экранирования "_" совпал бы с любым символом, а "%" — с чем угодно.
    assert client.get("/pages", params={"q": "50%"}).json()["total"] == 1
    assert client.get("/pages", params={"q": "5_"}).json()["total"] == 0


def test_pagination_returns_total_of_all_matches(client, session):
    for number in range(3):
        add_page(session, f"page-{number}", f"Page {number}", "topics/db")

    first = client.get("/pages", params={"limit": 2, "offset": 0}).json()
    second = client.get("/pages", params={"limit": 2, "offset": 2}).json()

    assert (first["total"], second["total"]) == (3, 3)
    assert [p["title"] for p in first["items"]] == ["Page 0", "Page 1"]
    assert [p["title"] for p in second["items"]] == ["Page 2"]


def test_limit_above_maximum_is_rejected(client):
    response = client.get("/pages", params={"limit": 1000})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "limit"]


def test_too_short_q_is_rejected(client):
    assert client.get("/pages", params={"q": "a"}).status_code == 422


def add_page_with_code(session) -> Page:
    page = Page(
        url=f"{BASE}topics/db/queries/",
        title="Making queries",
        doc_area="topics/db",
        content_hash="a" * 64,
        word_count=5,
        fetched_at=datetime(2026, 12, 21, 12, 0, tzinfo=UTC),
        sections=[
            Section(
                position=1,
                level=2,
                heading="Creating objects",
                anchor="creating-objects",
                text="Call save().\n\n[[code:0]]",
                word_count=3,
                code_blocks=[CodeBlock(position=0, language="python", code="b.save()")],
            ),
            Section(
                position=0,
                level=1,
                heading="Making queries",
                anchor="making-queries",
                text="Intro.",
                word_count=1,
            ),
        ],
    )
    session.add(page)
    session.commit()
    # Тест и API делят одну сессию (см. conftest). Очищаем её кэш объектов, чтобы
    # API читал страницу из базы, как в настоящем запросе с новой сессией.
    session.expunge_all()
    return page


def test_page_detail_has_sections_in_order_with_code(client, session):
    page = add_page_with_code(session)

    response = client.get(f"/pages/{page.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Making queries"
    assert body["fetched_at"] == "2026-12-21T12:00:00Z"
    # Секции добавлены в обратном порядке, а вернуться должны по position.
    assert [(s["position"], s["anchor"]) for s in body["sections"]] == [
        (0, "making-queries"),
        (1, "creating-objects"),
    ]
    assert body["sections"][0]["code_blocks"] == []
    assert body["sections"][1]["code_blocks"] == [
        {"position": 0, "language": "python", "code": "b.save()"}
    ]


def test_missing_page_returns_404(client):
    response = client.get("/pages/999999")

    assert response.status_code == 404
    assert response.json() == {"code": "page_not_found", "message": "Page 999999 not found"}


def test_non_integer_page_id_is_rejected(client):
    assert client.get("/pages/abc").status_code == 422


def test_page_detail_uses_fixed_number_of_queries(client, session):
    page = add_page_with_code(session)
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        client.get(f"/pages/{page.id}")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    # Страница, все секции, весь код: 3 запроса, сколько бы ни было секций.
    assert len(statements) == 3
