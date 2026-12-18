from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import GenerationJob, Project
from app.schemas import BlenderJobCreate, JobCreate, JobRead
from app.services.blender_pipeline import create_blender_jobs, get_methodology
from app.services.job_service import create_jobs, run_job, select_candidate

router = APIRouter(prefix="/api", tags=["jobs"])


@router.post("/projects/{project_id}/jobs", response_model=list[JobRead])
def create(project_id: str, payload: JobCreate, db: Session = Depends(get_db)):
    try:
        return create_jobs(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/projects/{project_id}/jobs", response_model=list[JobRead])
def list_jobs(project_id: str, db: Session = Depends(get_db)):
    return db.query(GenerationJob).filter(GenerationJob.project_id == project_id).order_by(GenerationJob.created_at.desc()).all()


@router.post("/jobs/{job_id}/run", response_model=JobRead)
def run(job_id: str, db: Session = Depends(get_db)):
    try:
        return run_job(db, job_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.post("/jobs/{job_id}/select", response_model=JobRead)
def select(job_id: str, candidate_path: str, db: Session = Depends(get_db)):
    try:
        return select_candidate(db, job_id, candidate_path)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/projects/{project_id}/blender-methodology")
def blender_methodology(project_id: str):
    return get_methodology()


@router.post("/projects/{project_id}/blender-jobs", response_model=list[JobRead])
def blender_jobs(project_id: str, payload: BlenderJobCreate, db: Session = Depends(get_db)):
    try:
        return create_blender_jobs(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
