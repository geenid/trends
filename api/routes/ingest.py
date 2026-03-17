from fastapi import APIRouter, Depends

from api.dependencies import repository_dependency
from db.repository import Repository
from schemas.ingest import IngestRunRequest, IngestRunResponse

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/runs", response_model=IngestRunResponse, status_code=201)
def create_ingest_run(
    payload: IngestRunRequest,
    repository: Repository = Depends(repository_dependency),
) -> IngestRunResponse:
    ingest_run = repository.get_or_create_ingest_run(
        source=payload.source,
        geo=payload.geo,
        hours=payload.hours,
        category_id=payload.category_id,
    )
    return IngestRunResponse.model_validate(ingest_run)


@router.get("/runs", response_model=list[IngestRunResponse])
def list_ingest_runs(
    repository: Repository = Depends(repository_dependency),
) -> list[IngestRunResponse]:
    runs = repository.list_ingest_runs()
    return [IngestRunResponse.model_validate(run) for run in runs]

