from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def record_pipeline_event() -> StageResult:
    logger.info("monitoring event requested")
    return StageResult(
        stage="monitoring",
        status="not_implemented",
        detail="Audit and metrics pipeline not wired yet.",
    )

