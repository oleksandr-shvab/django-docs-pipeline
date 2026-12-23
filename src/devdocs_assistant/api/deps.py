from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from devdocs_assistant.db import SessionLocal
from devdocs_assistant.repositories import PageRepository, StatsRepository


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_page_repository(session: SessionDep) -> PageRepository:
    return PageRepository(session)


def get_stats_repository(session: SessionDep) -> StatsRepository:
    return StatsRepository(session)


PageRepositoryDep = Annotated[PageRepository, Depends(get_page_repository)]
StatsRepositoryDep = Annotated[StatsRepository, Depends(get_stats_repository)]
