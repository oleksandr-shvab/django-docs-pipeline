from pydantic import BaseModel


class Paginated[T](BaseModel):
    """Ответ любого списка с пагинацией: одна форма для всех эндпоинтов."""

    total: int
    limit: int
    offset: int
    items: list[T]
