from io import BytesIO
from pathlib import Path
from typing import Literal
from zipfile import ZipFile

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Asset, Project, Review, StudioDraft, StudioTemplate, StudioVersion
from app.services.catalog import RULES, catalog, classify
from app.services.exporter import load_platform_specs
from app.services.ids import new_id
from app.services.files import project_dir, safe_name

router = APIRouter(prefix="/api/projects/{project_id}/studio", tags=["studio"])
MAX_PAGES = 32
MAX_PIXELS = 25_000_000


class Slot(BaseModel):
    hidden: bool = False
    locked: bool = False
    opacity: float = Field(default=1, ge=0, le=1)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    scale: float = Field(ge=0.05, le=2)
    angle: float = Field(ge=-180, le=180)
    cut: bool
    shadow: bool
    # Fractions removed from top and bottom before fitting to canvas.
    top: int = Field(ge=0, le=90)
    bottom: int = Field(ge=0, le=90)


class Layer(Slot):
    asset: str


class Layout(BaseModel):
    width: int = Field(ge=320, le=2400)
    height: int = Field(ge=320, le=3000)
    background: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    align: Literal["left", "center"]


class Template(Layout):
    name: str = Field(min_length=1, max_length=60)
    layers: list[Slot] = Field(min_length=1, max_length=10)


class Page(Layout):
    pageId: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    kind: Literal["main", "detail", "sku"] | None = None
    specId: str = Field(default="", max_length=40)
    title: str = Field(max_length=80)
    subtitle: str = Field(max_length=120)
    layers: list[Layer] = Field(max_length=10)


class Draft(BaseModel):
    revision: int = Field(ge=0)
    pages: list[Page] = Field(min_length=1, max_length=MAX_PAGES)


def require_project(project_id: str, db: Session = Depends(get_db)) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    return project


@router.get("/assets/{asset_id}")
def read_image(project_id: str, asset_id: str, thumb: bool = False, db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if not asset or asset.project_id != project_id:
        raise HTTPException(404, "找不到项目图片")
    path = Path(asset.path).resolve()
    if not path.is_relative_to(project_dir(project_id).resolve()) or not path.is_file():
        raise HTTPException(404, "原图丢失，请检查存储目录")
    try:
        with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "图片超过 2500 万像素")
            if not thumb and image.format == "JPEG" and image.getexif().get(274, 1) == 1:
                return Response(path.read_bytes(), media_type="image/jpeg",
                                headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})
            if thumb:
                image.thumbnail((240, 240))
            image = ImageOps.exif_transpose(image)
            buffer = BytesIO()
            image.convert("RGBA").save(buffer, "PNG", compress_level=2)
    except (Image.DecompressionBombError, OSError, ValueError) as exc:
        raise HTTPException(422, "无法读取图片，请使用 JPG、PNG 或 WebP") from exc
    return Response(buffer.getvalue(), media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/draft", response_model=Draft | None, response_model_exclude_unset=True)
def read_draft(project: Project = Depends(require_project), db: Session = Depends(get_db)):
    draft = db.get(StudioDraft, project.id)
    if draft:
        return {"revision": draft.revision, "pages": draft.pages}


@router.put("/draft")
def save_draft(payload: Draft, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    assets = {row.id for row in db.query(Asset.id).filter_by(project_id=project.id)}
    keys = [p.pageId for p in payload.pages if p.pageId]
    if len(keys) != len(set(keys)):
        raise HTTPException(422, "页面编号重复")
    for page in payload.pages:
        for layer in page.layers:
            if layer.asset not in assets or layer.top + layer.bottom >= 100:
                raise HTTPException(422, "图片来源或裁切范围有误")
    pages = [page.model_dump(exclude_unset=True) for page in payload.pages]
    revision = payload.revision + 1
    stale = HTTPException(409, "其他窗口已更新此项目。请先下载本页，再刷新页面。")
    if payload.revision == 0:
        db.add(StudioDraft(project_id=project.id, revision=revision, pages=pages))
    else:
        # Archive pre-upgrade drafts as well as every subsequent save.
        old = db.get(StudioDraft, project.id)
        if old and not db.get(StudioVersion, (project.id, old.revision)):
            db.add(StudioVersion(project_id=project.id, revision=old.revision, pages=old.pages))
        updated = db.query(StudioDraft).filter_by(project_id=project.id, revision=payload.revision).update(
            {"pages": pages, "revision": revision}
        )
        if not updated:
            raise stale
    db.add(StudioVersion(project_id=project.id, revision=revision, pages=pages))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise stale from exc
    return {"revision": revision}


@router.get("/catalog")
def get_catalog(project: Project = Depends(require_project), db: Session = Depends(get_db)):
    return catalog(db, project.id)


class TagChange(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=1000)
    kind: str


@router.patch("/catalog")
def label_assets(payload: TagChange, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    if payload.kind not in {*RULES, "other", "auto"}:
        raise HTTPException(422, "未知分类")
    rows = db.query(Asset).filter(Asset.project_id == project.id, Asset.id.in_(payload.ids)).all()
    if len(rows) != len(set(payload.ids)):
        raise HTTPException(404, "找不到项目素材")
    for asset in rows:
        asset.kind = classify(asset.filename) if payload.kind == "auto" else payload.kind
    db.commit()
    return catalog(db, project.id)


@router.get("/templates")
def templates(project: Project = Depends(require_project), db: Session = Depends(get_db)):
    return db.query(StudioTemplate).order_by(StudioTemplate.created_at.desc()).all()


@router.post("/templates")
def create_template(payload: Template, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    if not payload.name.strip() or any(s.top + s.bottom >= 100 for s in payload.layers):
        raise HTTPException(422, "检查名称和图层裁切范围")
    item = StudioTemplate(id=new_id("T"), name=payload.name.strip(), layout=payload.model_dump(exclude={"name"}))
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "模板名称已存在") from exc
    db.refresh(item)
    return item


@router.delete("/templates/{template_id}")
def remove_template(template_id: str, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    item = db.get(StudioTemplate, template_id)
    if not item:
        raise HTTPException(404, "模板不存在")
    db.delete(item)
    db.commit()
    return {"deleted": template_id}


@router.get("/versions")
def versions(project: Project = Depends(require_project), db: Session = Depends(get_db)):
    query = db.query(StudioVersion.revision, StudioVersion.created_at).filter_by(project_id=project.id)
    return [dict(revision=r, created_at=t) for r, t in query.order_by(StudioVersion.revision.desc())]


@router.get("/versions/{revision}")
def version(revision: int, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    item = db.get(StudioVersion, (project.id, revision))
    if not item:
        raise HTTPException(404, "版本不存在")
    return item


class Verdict(BaseModel):
    revision: int = Field(ge=1)
    pageId: str
    decision: Literal["approved", "rework", "submitted"]
    reviewer: str = Field(max_length=100)
    notes: str = Field(default="", max_length=1000)


@router.get("/reviews")
def reviews(revision: int | None = None, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    rows = db.query(Review).filter_by(project_id=project.id, target_type="studio_page")
    history = rows.order_by(Review.created_at.desc()).all()
    draft = db.get(StudioDraft, project.id)
    current = {p.get("pageId"): p for p in draft.pages} if draft else {}
    snapshots = {}
    results = []
    for row in history:
        valid = False
        if row.target_id in current and row.gate.isdecimal() and revision in (None, draft.revision):
            if row.gate not in snapshots:
                version = db.get(StudioVersion, (project.id, int(row.gate)))
                snapshots[row.gate] = {p.get("pageId"): p for p in version.pages} if version else {}
            valid = snapshots[row.gate].get(row.target_id) == current[row.target_id]
        results.append(dict(pageId=row.target_id, revision=row.gate, current=valid,
                            reviewer=row.reviewer, decision=row.decision, notes=row.notes,
                            created_at=row.created_at))
    return results


@router.post("/reviews")
def record_review(payload: Verdict, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    draft = db.get(StudioDraft, project.id)
    if not draft or draft.revision != payload.revision:
        raise HTTPException(409, "草稿版本已变化，请刷新并复核")
    page = next((p for p in draft.pages if p.get("pageId") == payload.pageId), None)
    if not page:
        raise HTTPException(404, "页面不存在")
    if not any(not layer.get("hidden") and layer.get("opacity", 1) for layer in page["layers"]):
        raise HTTPException(422, "页面没有可见图层")
    if not payload.reviewer.strip() or (payload.decision == "rework" and not payload.notes.strip()):
        raise HTTPException(422, "请填写审核人，退回时请说明修改要求")
    item = Review(id=new_id("R"), project_id=project.id, target_type="studio_page",
                  target_id=payload.pageId, gate=str(payload.revision), decision=payload.decision,
                  reviewer=payload.reviewer.strip(), notes=payload.notes.strip())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/platforms")
def platforms(project: Project = Depends(require_project)):
    return load_platform_specs()


@router.post("/zip")
async def download_zip(files: list[UploadFile], project: Project = Depends(require_project),
                       platforms: list[str] | None = Form(None), kinds: list[str] | None = Form(None)):
    config = load_platform_specs() if platforms else {}
    if platforms and (len(platforms) != len(files) or not kinds or len(kinds) != len(files)):
        raise HTTPException(422, "平台导出清单不完整")
    if not 1 <= len(files) <= MAX_PAGES * max(1, len(config)) or sum(f.size or 0 for f in files) > 100 * 1024**2:
        raise HTTPException(413, "每个平台最多 32 张，整包最多 100 MB")
    archive = BytesIO()
    counters = {}
    with ZipFile(archive, "w") as output:
        for index, file in enumerate(files, 1):
            content = await file.read()
            folder = ""
            size = None
            if platforms:
                key, kind = platforms[index-1], kinds[index-1]
                if key not in config or kind not in ("main", "detail", "sku"):
                    raise HTTPException(422, "未知平台或图片类型")
                spec = config[key].get(kind) or (config[key].get("main") if kind == "sku" else None)
                if not spec or spec["format"].upper() != "JPEG":
                    raise HTTPException(422, "当前平台未配置对应的 JPEG 规格")
                size = (spec["width"], spec["height"])
                if spec.get("max_kb") and len(content) > spec["max_kb"] * 1024:
                    raise HTTPException(413, f"第 {index} 张文件超过平台限制")
                folder = safe_name(key) + "/" + {"main":"主图", "detail":"详情", "sku":"SKU"}[kind] + "/"
            group = platforms[index-1] if platforms else ""
            counters[group] = counters.get(group, 0) + 1
            if counters[group] > MAX_PAGES:
                raise HTTPException(413, "每个平台最多 32 张")
            try:
                with Image.open(BytesIO(content), formats=["JPEG"]) as image:
                    if image.width > 2400 or image.height > 3000 or (size and image.size != size):
                        raise HTTPException(422, f"第 {index} 张图片尺寸不匹配")
                    image.verify()
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                raise HTTPException(422, f"第 {index} 张图片格式有误") from exc
            name = safe_name(Path(file.filename or "image").stem)[:60]
            output.writestr(f"{folder}{counters[group]:02d}_{name}.jpg", content)
    return Response(archive.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="images.zip"'})
