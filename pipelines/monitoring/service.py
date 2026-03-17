from core.logging import get_logger
from db.repository import Repository

logger = get_logger(__name__)


def record_audit_event(
    repository: Repository,
    *,
    action: str,
    subject_id: str,
    metadata: dict,
    actor_type: str = "system",
    actor_id: str = "ingest_service",
) -> None:
    repository.create_audit_event(
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        subject_id=subject_id,
        metadata_json=metadata,
    )
    logger.info(
        "audit event recorded action=%s subject_id=%s actor_type=%s actor_id=%s",
        action,
        subject_id,
        actor_type,
        actor_id,
    )
