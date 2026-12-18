from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Competitor, CompetitorSnapshot, Insight, Project
from app.schemas import CompetitorCreate, CompetitorRead, InsightRead, SnapshotRead
from app.services.competitor_analyzer import analyze_project_competitors
from app.services.competitor_collector import add_manual_snapshot, collect_competitor, public_url_is_supported
from app.services.ids import new_id

router = APIRouter(prefix="/api", tags=["competitors"])


@router.post("/projects/{project_id}/competitors", response_model=CompetitorRead)
def add_competitor(project_id: str, payload: CompetitorCreate, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    if not public_url_is_supported(payload.url):
        raise HTTPException(400, "请输入有效的 http/https 链接")
    competitor = Competitor(id=new_id("C"), project_id=project_id, **payload.model_dump())
    db.add(competitor)
    db.commit()
    db.refresh(competitor)
    return competitor


@router.get("/projects/{project_id}/competitors", response_model=list[CompetitorRead])
def list_competitors(project_id: str, db: Session = Depends(get_db)):
    return db.query(Competitor).filter(Competitor.project_id == project_id).order_by(Competitor.created_at.desc()).all()


@router.post("/competitors/{competitor_id}/collect", response_model=SnapshotRead)
def collect(competitor_id: str, db: Session = Depends(get_db)):
    return collect_competitor(db, competitor_id)


@router.post("/competitors/{competitor_id}/manual-snapshot", response_model=SnapshotRead)
async def manual_snapshot(
    competitor_id: str,
    files: list[UploadFile] = File(...),
    notes: str = "",
    db: Session = Depends(get_db),
):
    payload = []
    for file in files:
        payload.append((file.filename or "snapshot", await file.read(), file.content_type or ""))
    return add_manual_snapshot(db, competitor_id, payload, notes)


@router.get("/competitors/{competitor_id}/snapshots", response_model=list[SnapshotRead])
def list_snapshots(competitor_id: str, db: Session = Depends(get_db)):
    return db.query(CompetitorSnapshot).filter(CompetitorSnapshot.competitor_id == competitor_id).order_by(CompetitorSnapshot.collected_at.desc()).all()


@router.post("/projects/{project_id}/analyze-competitors", response_model=list[InsightRead])
def analyze(project_id: str, db: Session = Depends(get_db)):
    return analyze_project_competitors(db, project_id)


@router.get("/projects/{project_id}/insights", response_model=list[InsightRead])
def list_insights(project_id: str, db: Session = Depends(get_db)):
    return db.query(Insight).filter(Insight.project_id == project_id).order_by(Insight.score.desc()).all()
