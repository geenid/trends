from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def run_generation() -> StageResult:
    logger.info("generation requested")
    return StageResult(
        stage="generation",
        status="not_implemented",
        detail="Draft generation pipeline not wired yet.",
    )

