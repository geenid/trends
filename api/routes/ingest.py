from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import repository_dependency
from db.repository import Repository
from pipelines.ingest.service import (
    IngestError,
    InvalidIngestRequestError,
    SerpApiClientError,
    SerpApiConfigurationError,
    run_ingest,
)
from schemas.ingest import IngestRunRequest, IngestRunResponse

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/runs", response_model=IngestRunResponse, status_code=201)
def create_ingest_run(
    payload: IngestRunRequest,
    repository: Repository = Depends(repository_dependency),
) -> IngestRunResponse:
    try:
        ingest_run = run_ingest(payload, repository)
    except InvalidIngestRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SerpApiConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SerpApiClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except IngestError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return IngestRunResponse.model_validate(ingest_run)


@router.get("/runs", response_model=list[IngestRunResponse])
def list_ingest_runs(
    repository: Repository = Depends(repository_dependency),
) -> list[IngestRunResponse]:
    runs = repository.list_ingest_runs()
    return [IngestRunResponse.model_validate(run) for run in runs]
