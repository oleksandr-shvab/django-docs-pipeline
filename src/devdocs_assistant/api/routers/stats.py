from fastapi import APIRouter

from devdocs_assistant.api.deps import StatsRepositoryDep
from devdocs_assistant.api.schemas import Stats
from devdocs_assistant.models import CodeBlock, Page, Section

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("", response_model=Stats)
def get_stats(repo: StatsRepositoryDep) -> Stats:
    return Stats(
        pages=repo.count(Page),
        sections=repo.count(Section),
        code_blocks=repo.count(CodeBlock),
        code_blocks_by_language=repo.code_blocks_by_language(),
    )
