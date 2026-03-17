from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def run_media_assembly() -> StageResult:
    logger.info("media assembly requested")
    return StageResult(
        stage="media_assembly",
        status="not_implemented",
        detail="Render bundle assembly not wired yet.",
    )

