from pathlib import Path

from sqlalchemy.orm import Session

from app.models import Asset, Project, Review
from app.schemas import ProjectCreate, ReviewCreate
from app.services.catalog import classify
from app.services.files import image_info, project_dir, save_upload
from app.services.ids import new_id


def create_project(db: Session, payload: ProjectCreate) -> Project:
    project = Project(
        id=new_id("P"),
        name=payload.name,
        category=payload.category,
        platform=payload.platform,
        goal=payload.goal,
        price_band=payload.price_band,
        product_facts=payload.product_facts,
        brand_assets=payload.brand_assets,
        output_specs=payload.output_specs,
        competitor_criteria=payload.competitor_criteria,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    project_dir(project.id)
    return project


def add_asset(db: Session, project_id: str, kind: str, filename: str, content: bytes, mime: str = "") -> Asset:
    path = save_upload(project_id, "01_产品资产", filename, content)
    width, height = image_info(path)
    asset = Asset(
        id=new_id("A"),
        project_id=project_id,
        kind=classify(filename) if kind == "auto" else kind,
        filename=filename,
        path=str(path.resolve()),
        mime=mime,
        width=width,
        height=height,
        meta={"size": len(content)},
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def add_review(db: Session, project_id: str, payload: ReviewCreate) -> Review:
    review = Review(
        id=new_id("R"),
        project_id=project_id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reviewer=payload.reviewer,
        gate=payload.gate,
        decision=payload.decision,
        notes=payload.notes,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def export_project_tree(project_id: str) -> list[dict]:
    root = project_dir(project_id)
    result = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            result.append({"path": str(path), "size": path.stat().st_size})
    return result


def is_children_cup(project: Project) -> bool:
    label = project.name + project.category
    return "儿童" in label and ("杯" in label or "水具" in label)
