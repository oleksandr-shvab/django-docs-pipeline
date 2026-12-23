"""Запросы к базе. Здесь знают про SQL и SQLAlchemy; про HTTP и FastAPI — нет."""

from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from devdocs_assistant.models import Base, CodeBlock, Page, Section


class PageRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(
        self, *, doc_area: str | None, q: str | None, limit: int, offset: int
    ) -> tuple[Sequence[Page], int]:
        """Страница результатов и общее число совпадений (для пагинации)."""
        query = self._filtered(doc_area=doc_area, q=q)
        total = self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        pages = self.session.scalars(
            # id в конце — уникальный ключ: порядок стабилен между запросами,
            # поэтому страницы не теряются и не повторяются между offset-ами.
            query.order_by(Page.doc_area, Page.title, Page.id).limit(limit).offset(offset)
        ).all()
        return pages, total

    def get_with_sections(self, page_id: int) -> Page | None:
        """Страница с секциями и кодом за 3 запроса, сколько бы ни было секций."""
        return self.session.scalar(
            select(Page)
            .where(Page.id == page_id)
            .options(selectinload(Page.sections).selectinload(Section.code_blocks))
        )

    def _filtered(self, *, doc_area: str | None, q: str | None) -> Select[Page]:
        query = select(Page)
        if doc_area is not None:
            query = query.where(Page.doc_area == doc_area)
        if q is not None:
            pattern = f"%{_escape_like(q)}%"
            query = query.where(
                or_(
                    Page.title.ilike(pattern, escape="\\"),
                    # EXISTS: страница попадёт один раз, сколько бы секций ни совпало.
                    Page.sections.any(Section.text.ilike(pattern, escape="\\")),
                )
            )
        return query


class StatsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def count(self, model: type[Base]) -> int:
        return self.session.scalar(select(func.count()).select_from(model)) or 0

    def code_blocks_by_language(self) -> dict[str, int]:
        """Самые частые языки первыми; при равенстве — по алфавиту."""
        language_count = func.count().label("count")
        rows = self.session.execute(
            select(CodeBlock.language, language_count)
            .group_by(CodeBlock.language)
            .order_by(language_count.desc(), CodeBlock.language)
        ).all()
        return {language: count for language, count in rows}


def _escape_like(text: str) -> str:
    """% и _ в запросе пользователя — обычные символы, а не шаблоны LIKE."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
