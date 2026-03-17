from core.logging import get_logger
from pipelines.base import StageResult

logger = get_logger(__name__)


def run_compliance() -> StageResult:
    logger.info("compliance requested")
    return StageResult(
        stage="compliance",
        status="not_implemented",
        detail="Compliance policy gate not wired yet.",
    )

