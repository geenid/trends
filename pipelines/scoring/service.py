from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def run_scoring() -> StageResult:
    logger.info("scoring requested")
    return StageResult(
        stage="scoring",
        status="not_implemented",
        detail="Topic ranking pipeline not wired yet.",
    )

