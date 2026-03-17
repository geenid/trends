from pipelines.ingest.service import run_ingest
from schemas.ingest import IngestRunRequest


def run_daily_ingest() -> dict[str, str]:
    result = run_ingest(
        IngestRunRequest(
            geo="NL",
            hours=24,
            category_id=None,
        )
    )
    return {
        "stage": result.stage,
        "status": result.status,
        "detail": result.detail,
    }

