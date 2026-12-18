from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Competitor, Project, Schedule
from app.services.competitor_analyzer import analyze_project_competitors
from app.services.competitor_collector import collect_competitor
from app.services.ids import new_id


def create_schedule(db: Session, project_id: str, name: str, cron: str, competitor_ids: list[str], enabled: bool = True) -> Schedule:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    schedule = Schedule(
        id=new_id("S"),
        project_id=project_id,
        name=name,
        cron=cron,
        competitor_ids=competitor_ids,
        enabled=enabled,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


def list_schedules(db: Session, project_id: str) -> list[Schedule]:
    return db.query(Schedule).filter(Schedule.project_id == project_id).order_by(Schedule.created_at).all()


def run_schedule_now(db: Session, schedule_id: str) -> dict:
    schedule = db.get(Schedule, schedule_id)
    if not schedule:
        raise ValueError("计划不存在")
    query = db.query(Competitor).filter(Competitor.project_id == schedule.project_id)
    if schedule.competitor_ids:
        query = query.filter(Competitor.id.in_(schedule.competitor_ids))
    competitors = query.all()
    results = []
    for competitor in competitors:
        snapshot = collect_competitor(db, competitor.id)
        results.append({"competitor_id": competitor.id, "snapshot_id": snapshot.id, "status": snapshot.status})
    insights = analyze_project_competitors(db, schedule.project_id)
    schedule.last_run = datetime.utcnow()
    db.commit()
    return {"schedule_id": schedule.id, "results": results, "insight_count": len(insights)}
