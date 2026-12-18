from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Schedule
from app.schemas import ScheduleCreate
from app.services.learning_service import generate_learning_report
from app.services.scheduler_service import create_schedule, list_schedules, run_schedule_now

router = APIRouter(prefix="/api/projects", tags=["learning"])


@router.post("/{project_id}/schedules")
def create_schedule_api(project_id: str, payload: ScheduleCreate, db: Session = Depends(get_db)):
    try:
        return create_schedule(db, project_id, payload.name, payload.cron, payload.competitor_ids, payload.enabled)
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.get("/{project_id}/schedules")
def list_schedule_api(project_id: str, db: Session = Depends(get_db)):
    return list_schedules(db, project_id)


@router.post("/schedules/{schedule_id}/run")
def run_schedule_api(schedule_id: str, db: Session = Depends(get_db)):
    try:
        return run_schedule_now(db, schedule_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.post("/{project_id}/learning-report")
def learning_report(project_id: str, db: Session = Depends(get_db)):
    try:
        return generate_learning_report(db, project_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
