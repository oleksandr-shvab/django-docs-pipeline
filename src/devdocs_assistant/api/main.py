from fastapi import FastAPI

from devdocs_assistant.api.exceptions import register_exception_handlers
from devdocs_assistant.api.routers import pages, stats

app = FastAPI(title="DevDocs Assistant API")
register_exception_handlers(app)

app.include_router(pages.router)
app.include_router(stats.router)
