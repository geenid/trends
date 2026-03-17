from pydantic import BaseModel


class RankedTopic(BaseModel):
    topic_id: str
    score: float
    score_breakdown: dict
    novelty_cluster_id: str
    risk_level: str
    feasibility: str
    selected_for_generation: bool

