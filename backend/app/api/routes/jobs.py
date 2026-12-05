from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.processing_job import ProcessingJob
from app.models.user import User
from app.schemas.video import ProcessingJobResponse
from app.services.jobs.manager import prepare_job_for_retry
from app.workers.tasks import dispatch_processing_job

router = APIRouter(prefix="/jobs", tags=["Processing Jobs"])


@router.get("", response_model=list[ProcessingJobResponse])
def list_jobs(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProcessingJobResponse]:
    jobs = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.owner_id == current_user.id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(limit)
        .all()
    )
    return [ProcessingJobResponse.model_validate(j) for j in jobs]


@router.get("/{job_id}", response_model=ProcessingJobResponse)
def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProcessingJobResponse:
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id, ProcessingJob.owner_id == current_user.id).first()
    if not job:
        raise ResourceNotFoundError("Processing job not found.", code="JOB_NOT_FOUND")
    return ProcessingJobResponse.model_validate(job)


@router.post("/{job_id}/retry", response_model=ProcessingJobResponse)
def retry_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProcessingJobResponse:
    """Retry a failed or paused job from its last completed segment checkpoint."""
    job = prepare_job_for_retry(db, job_id=job_id, owner_id=current_user.id)
    dispatch_processing_job(job, db)
    db.refresh(job)
    return ProcessingJobResponse.model_validate(job)
