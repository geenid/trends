from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def run_review() -> StageResult:
    logger.info("review requested")
    return StageResult(
        stage="review",
        status="not_implemented",
        detail="Review workflow not wired yet.",
    )

