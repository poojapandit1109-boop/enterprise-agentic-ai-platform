from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.schemas.health import (
    LivenessResponse,
    ReadinessResponse,
)
from src.config import get_settings
from src.database.connection import check_database_connection
from src.database.redis_client import check_redis_connection

router = APIRouter(prefix="/health", tags=["Health"])


def _check_dependency(checker) -> bool:
    """Return False when a dependency check fails unexpectedly."""

    try:
        return bool(checker())
    except Exception:
        return False


@router.get("/live", response_model=LivenessResponse)
def liveness():
    """Check whether the API process is running."""

    return {"status": "ok"}


@router.get("/ready", response_model=ReadinessResponse)
def readiness():
    """Check whether required infrastructure is available."""

    settings = get_settings()

    dependencies = {
        "postgresql": _check_dependency(check_database_connection),
        "redis": _check_dependency(check_redis_connection),
    }

    is_ready = all(dependencies.values())

    response = ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        app_name=settings.app_name,
        dependencies=dependencies,
    )

    if not is_ready:
        return JSONResponse(
            status_code=503,
            content=response.model_dump(),
        )

    return response
