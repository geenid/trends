from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import repository_dependency
from db.repository import Repository
from pipelines.compliance.service import (
    ComplianceError,
    InvalidComplianceRequestError,
    run_compliance,
)
from schemas.compliance import (
    ComplianceDecisionResponse,
    ComplianceRunRequest,
    ComplianceRunResponse,
)

router = APIRouter(prefix="/compliance", tags=["compliance"])


@router.post("/runs", response_model=ComplianceRunResponse, status_code=201)
def create_compliance_run(
    payload: ComplianceRunRequest,
    repository: Repository = Depends(repository_dependency),
) -> ComplianceRunResponse:
    try:
        compliance_run = run_compliance(payload, repository)
    except InvalidComplianceRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ComplianceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ComplianceRunResponse.model_validate(compliance_run)


@router.get("/runs", response_model=list[ComplianceRunResponse])
def list_compliance_runs(
    repository: Repository = Depends(repository_dependency),
) -> list[ComplianceRunResponse]:
    compliance_runs = repository.list_compliance_runs()
    return [ComplianceRunResponse.model_validate(compliance_run) for compliance_run in compliance_runs]


@router.get("/runs/{compliance_run_id}/decisions", response_model=list[ComplianceDecisionResponse])
def list_compliance_decisions(
    compliance_run_id: str,
    repository: Repository = Depends(repository_dependency),
) -> list[ComplianceDecisionResponse]:
    compliance_run = repository.get_compliance_run(compliance_run_id)
    if compliance_run is None:
        raise HTTPException(status_code=404, detail=f"Unknown compliance run: {compliance_run_id}")
    decisions = repository.list_compliance_decisions(compliance_run_id)
    return [ComplianceDecisionResponse.model_validate(decision) for decision in decisions]
