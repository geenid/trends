from fastapi import FastAPI

from api.routes.compliance import router as compliance_router
from api.routes.generation import router as generation_router
from api.routes.health import router as health_router
from api.routes.ingest import router as ingest_router
from api.routes.review import router as review_router
from api.routes.scoring import router as scoring_router
from core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="man-in-the-middle",
        version="0.1.0",
        docs_url="/docs" if settings.app_env != "prod" else None,
        redoc_url="/redoc" if settings.app_env != "prod" else None,
    )
    app.include_router(health_router)
    app.include_router(ingest_router)
    app.include_router(scoring_router)
    app.include_router(generation_router)
    app.include_router(compliance_router)
    app.include_router(review_router)
    return app


app = create_app()
