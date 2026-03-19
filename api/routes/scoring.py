from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import repository_dependency
from db.repository import Repository
from pipelines.scoring.service import (
    InvalidScoringRequestError,
    ScoringError,
    run_scoring,
)
from schemas.scoring import RankedTopicResponse, ScoringRunRequest, ScoringRunResponse

router = APIRouter(prefix="/scoring", tags=["scoring"])


@router.post("/runs", response_model=ScoringRunResponse, status_code=201)
def create_scoring_run(
    payload: ScoringRunRequest,
    repository: Repository = Depends(repository_dependency),
) -> ScoringRunResponse:
    try:
        scoring_run = run_scoring(payload, repository)
    except InvalidScoringRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ScoringError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ScoringRunResponse.model_validate(scoring_run)


@router.get("/runs", response_model=list[ScoringRunResponse])
def list_scoring_runs(
    repository: Repository = Depends(repository_dependency),
) -> list[ScoringRunResponse]:
    scoring_runs = repository.list_scoring_runs()
    return [ScoringRunResponse.model_validate(scoring_run) for scoring_run in scoring_runs]


@router.get("/runs/{scoring_run_id}/topics", response_model=list[RankedTopicResponse])
def list_ranked_topics(
    scoring_run_id: str,
    repository: Repository = Depends(repository_dependency),
) -> list[RankedTopicResponse]:
    scoring_run = repository.get_scoring_run(scoring_run_id)
    if scoring_run is None:
        raise HTTPException(status_code=404, detail=f"Unknown scoring run: {scoring_run_id}")
    ranked_topics = repository.list_ranked_topics(scoring_run_id)
    return [RankedTopicResponse.model_validate(ranked_topic) for ranked_topic in ranked_topics]
