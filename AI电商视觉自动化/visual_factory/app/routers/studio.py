from io import BytesIO
from pathlib import Path
from typing import Literal
from zipfile import ZipFile

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Asset, Project, StudioDraft
from app.services.files import project_dir, safe_name

router = APIRouter(prefix="/api/projects/{project_id}/studio", tags=["studio"])
MAX_PAGES = 32
MAX_PIXELS = 25_000_000


class Layer(BaseModel):
    asset: str
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    scale: float = Field(ge=0.05, le=2)
    angle: float = Field(ge=-180, le=180)
    cut: bool
    shadow: bool
    # Fractions removed from top and bottom before fitting to canvas.
    top: int = Field(ge=0, le=90)
    bottom: int = Field(ge=0, le=90)


class Page(BaseModel):
    specId: str = Field(default="", max_length=40)
    width: int = Field(ge=320, le=2400)
    height: int = Field(ge=320, le=3000)
    title: str = Field(max_length=80)
    subtitle: str = Field(max_length=120)
    background: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    align: Literal["left", "center"]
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


@router.get("/draft", response_model=Draft | None)
def read_draft(project: Project = Depends(require_project), db: Session = Depends(get_db)):
    return db.get(StudioDraft, project.id)


@router.put("/draft")
def save_draft(payload: Draft, project: Project = Depends(require_project), db: Session = Depends(get_db)):
    assets = {row.id for row in db.query(Asset.id).filter_by(project_id=project.id)}
    for page in payload.pages:
        for layer in page.layers:
            if layer.asset not in assets or layer.top + layer.bottom >= 100:
                raise HTTPException(422, "图片来源或裁切范围有误")
    pages = [page.model_dump() for page in payload.pages]
    revision = payload.revision + 1
    stale = HTTPException(409, "其他窗口已更新此项目。请先下载本页，再刷新页面。")
    if payload.revision == 0:
        db.add(StudioDraft(project_id=project.id, revision=revision, pages=pages))
    else:
        updated = db.query(StudioDraft).filter_by(project_id=project.id, revision=payload.revision).update(
            {"pages": pages, "revision": revision}
        )
        if not updated:
            raise stale
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise stale from exc
    return {"revision": revision}


@router.post("/zip")
async def download_zip(files: list[UploadFile], project: Project = Depends(require_project)):
    if not 1 <= len(files) <= MAX_PAGES or sum(f.size or 0 for f in files) > 100 * 1024**2:
        raise HTTPException(413, "每套最多 32 张、100 MB")
    archive = BytesIO()
    with ZipFile(archive, "w") as output:
        for index, file in enumerate(files, 1):
            content = await file.read()
            try:
                with Image.open(BytesIO(content), formats=["JPEG"]) as image:
                    if image.width > 2400 or image.height > 3000:
                        raise HTTPException(413, "导出尺寸超出限制")
                    image.verify()
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                raise HTTPException(422, f"第 {index} 张图片格式有误") from exc
            name = safe_name(Path(file.filename or "image").stem)[:60]
            output.writestr(f"{index:02d}_{name}.jpg", content)
    return Response(archive.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="images.zip"'})
