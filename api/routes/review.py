from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import repository_dependency
from db.repository import Repository
from pipelines.review.service import (
    InvalidReviewRequestError,
    ReviewError,
    create_review_decision,
    list_review_candidates,
)
from schemas.review import ReviewCandidate, ReviewDecisionRequest, ReviewDecisionResponse

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/candidates/{compliance_run_id}", response_model=list[ReviewCandidate])
def get_review_candidates(
    compliance_run_id: str,
    repository: Repository = Depends(repository_dependency),
) -> list[ReviewCandidate]:
    try:
        return list_review_candidates(compliance_run_id, repository)
    except InvalidReviewRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/decisions", response_model=ReviewDecisionResponse, status_code=201)
def submit_review_decision(
    payload: ReviewDecisionRequest,
    repository: Repository = Depends(repository_dependency),
) -> ReviewDecisionResponse:
    try:
        decision = create_review_decision(payload, repository)
    except InvalidReviewRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ReviewError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ReviewDecisionResponse.model_validate(decision)


@router.get("/decisions", response_model=list[ReviewDecisionResponse])
def get_review_decisions(
    repository: Repository = Depends(repository_dependency),
) -> list[ReviewDecisionResponse]:
    decisions = repository.list_review_decisions()
    return [ReviewDecisionResponse.model_validate(decision) for decision in decisions]
