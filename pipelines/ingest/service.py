from core.logging import get_logger
from pipelines.base import StageResult
from schemas.ingest import IngestRunRequest

logger = get_logger(__name__)


def run_ingest(request: IngestRunRequest) -> StageResult:
    logger.info("ingest requested for geo=%s hours=%s", request.geo, request.hours)
    return StageResult(
        stage="ingest",
        status="not_implemented",
        detail="SerpApi ingest pipeline not wired yet.",
    )

