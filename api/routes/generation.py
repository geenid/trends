from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import repository_dependency
from db.repository import Repository
from pipelines.generation.service import (
    GenerationError,
    InvalidGenerationRequestError,
    run_generation,
)
from schemas.generation import DraftPackResponse, GenerationRunRequest, GenerationRunResponse

router = APIRouter(prefix="/generation", tags=["generation"])


@router.post("/runs", response_model=GenerationRunResponse, status_code=201)
def create_generation_run(
    payload: GenerationRunRequest,
    repository: Repository = Depends(repository_dependency),
) -> GenerationRunResponse:
    try:
        generation_run = run_generation(payload, repository)
    except InvalidGenerationRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GenerationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return GenerationRunResponse.model_validate(generation_run)


@router.get("/runs", response_model=list[GenerationRunResponse])
def list_generation_runs(
    repository: Repository = Depends(repository_dependency),
) -> list[GenerationRunResponse]:
    generation_runs = repository.list_generation_runs()
    return [GenerationRunResponse.model_validate(generation_run) for generation_run in generation_runs]


@router.get("/runs/{generation_run_id}/drafts", response_model=list[DraftPackResponse])
def list_draft_packs(
    generation_run_id: str,
    repository: Repository = Depends(repository_dependency),
) -> list[DraftPackResponse]:
    generation_run = repository.get_generation_run(generation_run_id)
    if generation_run is None:
        raise HTTPException(status_code=404, detail=f"Unknown generation run: {generation_run_id}")
    draft_packs = repository.list_draft_packs(generation_run_id)
    return [DraftPackResponse.model_validate(draft_pack) for draft_pack in draft_packs]
