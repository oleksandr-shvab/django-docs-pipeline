from datetime import UTC, datetime

from devdocs_assistant.models import CodeBlock, Page, Section


def test_stats_on_empty_database(client):
    response = client.get("/stats")

    assert response.status_code == 200
    assert response.json() == {
        "pages": 0,
        "sections": 0,
        "code_blocks": 0,
        "code_blocks_by_language": {},
    }


def test_stats_counts_rows_and_groups_code_by_language(client, session):
    code = [
        CodeBlock(position=0, language="python", code="a = 1"),
        CodeBlock(position=1, language="pycon", code=">>> a"),
        CodeBlock(position=2, language="python", code="b = 2"),
    ]
    session.add(
        Page(
            url="https://docs.djangoproject.com/en/6.1/topics/db/queries/",
            title="Making queries",
            doc_area="topics/db",
            content_hash="0" * 64,
            word_count=10,
            fetched_at=datetime.now(UTC),
            sections=[
                Section(
                    position=0,
                    level=1,
                    heading="Making queries",
                    anchor="making-queries",
                    text="Intro.",
                    word_count=1,
                ),
                Section(
                    position=1,
                    level=2,
                    heading="Creating objects",
                    anchor="creating-objects",
                    text="[[code:0]] [[code:1]] [[code:2]]",
                    word_count=3,
                    code_blocks=code,
                ),
            ],
        )
    )
    session.commit()

    response = client.get("/stats")

    assert response.status_code == 200
    assert response.json() == {
        "pages": 1,
        "sections": 2,
        "code_blocks": 3,
        "code_blocks_by_language": {"python": 2, "pycon": 1},
    }
    # Самый частый язык — первым.
    assert list(response.json()["code_blocks_by_language"]) == ["python", "pycon"]
