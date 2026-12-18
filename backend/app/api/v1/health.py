from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.infrastructure.database.session import get_db

router = APIRouter(tags=["Health"])


@router.get("", summary="Public liveness and readiness check")
def health_check(db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Return application metadata and provider readiness."""
    settings = get_settings()
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db_status = "error"

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "providers": {
            "database": db_status,
            "ai_provider": settings.AI_PROVIDER,
            "open_data_provider": settings.OPEN_DATA_PROVIDER,
            "storage_provider": settings.STORAGE_PROVIDER,
        },
    }
