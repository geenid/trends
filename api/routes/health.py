from fastapi import APIRouter
from fastapi import Depends

from api.dependencies import repository_dependency
from core.config import get_settings
from db.repository import Repository

router = APIRouter(tags=["health"])


@router.get("/health")
def healthcheck(repository: Repository = Depends(repository_dependency)) -> dict[str, str]:
    settings = get_settings()
    db_health = repository.health()
    return {
        "status": "ok",
        "app_env": settings.app_env,
        "project_name": settings.project_name,
        "database": db_health["status"],
    }

