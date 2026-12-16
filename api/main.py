"""FastAPI application entry point."""

from fastapi import FastAPI

from api.exception_handlers import handle_unexpected_exception
from api.routes.health import router as health_router
from api.routes.tasks import router as tasks_router
from src.config import get_settings

settings = get_settings()

docs_url = "/docs" if settings.expose_api_docs else None
redoc_url = "/redoc" if settings.expose_api_docs else None
openapi_url = "/openapi.json" if settings.expose_api_docs else None

app = FastAPI(
    title=settings.app_name,
    description=(
        "Enterprise multi-agent AI platform "
        "for research, analytics, and decision support."
    ),
    version="0.1.0",
    docs_url=docs_url,
    redoc_url=redoc_url,
    openapi_url=openapi_url,
)

app.add_exception_handler(
    Exception,
    handle_unexpected_exception,
)

# Register API routers
app.include_router(health_router)
app.include_router(tasks_router)


@app.get("/", tags=["General"])
def root():
    """Return basic application information."""

    return {
        "application": settings.app_name,
        "environment": settings.app_env,
        "version": "0.1.0",
        "status": "running",
        "documentation": docs_url,
    }
