"""Local cataloguing rules for product shots. Keep source files untouched."""
import re

from sqlalchemy.orm import Session

from app.models import Asset

RULES = {
    "reference": r"参考|竞品|对标|截图|reference|competitor",
    "background": r"背景|底图|backdrop|background",
    "sku": r"sku|选项|规格图|款式|色卡|单品",
    "scene": r"场景|使用中|上手|场景照|lifestyle|scene",
    "detail": r"近景|局部|细节|特写|弯折|牌角|牌面|牌背|扇面|双王|纹理|detail|macro",
    "packaging": r"盒|包装|袋装|箱装|packag|box",
    "angle": r"侧面|背面|俯视|斜拍|侧视|背视|side|back",
    "hero": r"首图|主图|正面|正视|白底|hero|front",
}


def classify(filename: str) -> str:
    return next((key for key, pattern in RULES.items() if re.search(pattern, filename, re.I)), "other")


def catalog(db: Session, project_id: str) -> list[dict]:
    # Upload order is independent of filters and edits. IDs disambiguate identical filenames.
    photos = db.query(Asset).filter(
        Asset.project_id == project_id, Asset.width > 0, Asset.height > 0
    ).order_by(Asset.created_at, Asset.id).all()
    results = []
    for number, asset in enumerate(photos, 1):
        source = re.match(r"^(\d{1,4})(?=\D|$)", asset.filename)
        results.append(dict(
            id=asset.id, filename=asset.filename, width=asset.width, height=asset.height,
            kind=asset.kind, suggested=classify(asset.filename), code=f"A{number:03d}",
            source=int(source[1]) if source else None,
        ))
    return results
