from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def publish_to_youtube() -> StageResult:
    logger.info("youtube publish requested")
    return StageResult(
        stage="publish.youtube",
        status="not_implemented",
        detail="YouTube publish adapter not wired yet.",
    )

