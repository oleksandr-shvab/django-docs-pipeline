from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Ошибка, которую клиент должен увидеть: свой HTTP-код, машинный code и текст."""

    status_code = 400
    code = "app_error"
    message_template = "An application error occurred."

    def __init__(self, **params: Any) -> None:
        self.params = params
        super().__init__(self.message)

    @property
    def message(self) -> str:
        return self.message_template.format(**self.params)


class PageNotFoundError(AppError):
    status_code = 404
    code = "page_not_found"
    message_template = "Page {page_id} not found"

    def __init__(self, page_id: int) -> None:
        super().__init__(page_id=page_id)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )
