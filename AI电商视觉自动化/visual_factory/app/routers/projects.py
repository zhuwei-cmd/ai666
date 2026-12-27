from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import Asset, GenerationJob, ImageSpec, Metric, Project, Review
from app.schemas import AssetRead, ImageSpecCreate, ImageSpecRead, MetricCreate, ProjectCreate, ProjectRead, ReviewCreate
from app.services.brief_service import generate_brief
from app.services.compositor import composite_product
from app.services.exporter import export_image, load_platform_specs
from app.services.files import ensure_subdir
from app.services.ids import new_id
from app.services.project_service import add_asset, add_review, create_project

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=ProjectRead)
def create(payload: ProjectCreate, db: Session = Depends(get_db)):
    return create_project(db, payload)


@router.get("", response_model=list[ProjectRead])
def list_projects(db: Session = Depends(get_db)):
    return db.query(Project).order_by(Project.created_at.desc()).all()


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    return project


@router.post("/{project_id}/assets", response_model=AssetRead)
async def upload_asset(
    project_id: str,
    kind: str = "reference",
    file: UploadFile = File(...),
    image_only: bool = False,
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    limit = settings.max_image_mb * 1024**2
    content = await file.read(limit + 1 if image_only else -1)
    if image_only:
        if len(content) > limit:
            raise HTTPException(413, f"单张上限 {settings.max_image_mb} MB")
        try:
            with Image.open(BytesIO(content), formats=["JPEG", "PNG", "WEBP"]) as image:
                if image.width * image.height > 25_000_000:
                    raise HTTPException(413, "图片超过 2500 万像素")
                image.load()
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise HTTPException(422, "请上传有效的 JPG、PNG 或 WebP 图片") from exc
    return add_asset(db, project_id, kind, file.filename or "asset", content, file.content_type or "")


@router.get("/{project_id}/assets", response_model=list[AssetRead])
def list_assets(project_id: str, db: Session = Depends(get_db)):
    return db.query(Asset).filter(Asset.project_id == project_id).order_by(Asset.created_at).all()


@router.post("/{project_id}/brief")
def create_brief(project_id: str, db: Session = Depends(get_db)):
    try:
        return generate_brief(db, project_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/{project_id}/image-specs", response_model=list[ImageSpecRead])
def list_image_specs(project_id: str, db: Session = Depends(get_db)):
    return db.query(ImageSpec).filter(ImageSpec.project_id == project_id).order_by(ImageSpec.image_no).all()


@router.post("/{project_id}/image-specs", response_model=ImageSpecRead)
def create_image_spec(project_id: str, payload: ImageSpecCreate, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    spec = ImageSpec(id=new_id("IS"), project_id=project_id, **payload.model_dump())
    db.add(spec)
    db.commit()
    db.refresh(spec)
    return spec


@router.post("/{project_id}/reviews")
def create_review(project_id: str, payload: ReviewCreate, db: Session = Depends(get_db)):
    return add_review(db, project_id, payload)


@router.post("/{project_id}/metrics")
def create_metric(project_id: str, payload: MetricCreate, db: Session = Depends(get_db)):
    metric = Metric(id=new_id("M"), project_id=project_id, **payload.model_dump())
    db.add(metric)
    db.commit()
    db.refresh(metric)
    return metric


@router.post("/{project_id}/composite")
def composite(
    project_id: str,
    job_id: str,
    product_asset_id: str,
    db: Session = Depends(get_db),
):
    job = db.get(GenerationJob, job_id)
    product = db.get(Asset, product_asset_id)
    if not job or not product or job.project_id != project_id or product.project_id != project_id:
        raise HTTPException(404, "任务或产品资产不存在")
    if not job.selected_path:
        raise HTTPException(400, "任务尚未选择候选图")
    spec = db.get(ImageSpec, job.image_spec_id)
    output_dir = ensure_subdir(project_id, "10_合成工程")
    output_path = output_dir / f"{spec.image_no}_{spec.role}_合成_v01.jpg"
    result = composite_product(
        background_path=job.selected_path,
        product_path=product.path,
        output_path=str(output_path),
        copy=spec.copy,
        info_bar=spec.message,
    )
    return {"path": result}


@router.post("/{project_id}/export")
def export(
    project_id: str,
    source_path: str,
    platform: str,
    size_key: str = "main",
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    specs = load_platform_specs().get(platform, {})
    spec = specs.get(size_key)
    if not spec:
        raise HTTPException(400, "平台规格不存在")
    output_dir = ensure_subdir(project_id, "11_平台交付")
    suffix = ".jpg" if spec["format"].upper() == "JPEG" else f".{spec['format'].lower()}"
    output_path = output_dir / f"{platform}_{size_key}_{Path(source_path).stem}{suffix}"
    result = export_image(
        source_path=source_path,
        output_path=str(output_path),
        width=spec["width"],
        height=spec["height"],
        fmt=spec["format"],
        max_kb=spec.get("max_kb", 0),
    )
    return {"path": result, "spec": spec}
