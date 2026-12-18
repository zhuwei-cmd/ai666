import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import SessionLocal  # noqa: E402
from app.models import Competitor, Schedule  # noqa: E402
from app.services.scheduler_service import run_schedule_now  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="刷新竞品快照并重新提炼洞察")
    parser.add_argument("--project-id", help="只刷新指定项目；不填则运行所有启用计划")
    parser.add_argument("--schedule-id", help="运行指定计划")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.schedule_id:
            print(run_schedule_now(db, args.schedule_id))
            return
        if args.project_id:
            competitors = db.query(Competitor).filter(Competitor.project_id == args.project_id).all()
            schedules = db.query(Schedule).filter(Schedule.project_id == args.project_id, Schedule.enabled.is_(True)).all()
            if not schedules:
                print("该项目没有启用计划；请在界面或 API 中创建竞品更新计划。")
                return
        else:
            schedules = db.query(Schedule).filter(Schedule.enabled.is_(True)).all()
        for schedule in schedules:
            print(run_schedule_now(db, schedule.id))
    finally:
        db.close()


if __name__ == "__main__":
    main()
