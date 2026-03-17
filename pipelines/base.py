from dataclasses import dataclass


@dataclass(slots=True)
class StageResult:
    stage: str
    status: str
    detail: str

