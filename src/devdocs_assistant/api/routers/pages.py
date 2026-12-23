from typing import Annotated

from fastapi import APIRouter, Query

from devdocs_assistant.api.deps import PageRepositoryDep
from devdocs_assistant.api.exceptions import PageNotFoundError
from devdocs_assistant.api.filters import PageFilterParams
from devdocs_assistant.api.pagination import Paginated
from devdocs_assistant.api.schemas import PageDetail, PageSummary

router = APIRouter(prefix="/pages", tags=["pages"])


@router.get("", response_model=Paginated[PageSummary])
def list_pages(
    filters: Annotated[PageFilterParams, Query()], repo: PageRepositoryDep
) -> Paginated[PageSummary]:
    pages, total = repo.list(
        doc_area=filters.doc_area, q=filters.q, limit=filters.limit, offset=filters.offset
    )
    return Paginated(
        total=total,
        limit=filters.limit,
        offset=filters.offset,
        items=[PageSummary.model_validate(page) for page in pages],
    )


@router.get("/{page_id}", response_model=PageDetail)
def get_page(page_id: int, repo: PageRepositoryDep) -> PageDetail:
    page = repo.get_with_sections(page_id)
    if page is None:
        raise PageNotFoundError(page_id=page_id)
    return PageDetail.model_validate(page)
