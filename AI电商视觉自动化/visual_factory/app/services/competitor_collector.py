import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Competitor, CompetitorAsset, CompetitorSnapshot
from app.services.files import safe_name
from app.services.ids import new_id


def _extract_json_ld(soup: BeautifulSoup) -> list[dict]:
    items: list[dict] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text() or ""
        try:
            data = json.loads(raw)
        except Exception:
            continue
        stack = [data]
        while stack:
            current = stack.pop()
            if isinstance(current, dict):
                if current.get("@type") in {"Product", "ProductGroup"}:
                    items.append(current)
                stack.extend(current.values())
            elif isinstance(current, list):
                stack.extend(current)
    return items


def _clean_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def fetch_public_page(url: str) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; VisualFactory/0.1; +public-page-research)",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    with httpx.Client(timeout=settings.request_timeout, follow_redirects=True, headers=headers) as client:
        response = client.get(url)
        response.raise_for_status()
        html = response.text

    soup = BeautifulSoup(html, "html.parser")
    title = _clean_text(soup.title.get_text() if soup.title else "")
    description = ""
    meta = soup.find("meta", attrs={"name": re.compile("description", re.I)})
    if meta and meta.get("content"):
        description = _clean_text(meta["content"])

    og_image = ""
    og = soup.find("meta", attrs={"property": "og:image"})
    if og and og.get("content"):
        og_image = urljoin(str(response.url), og["content"])

    text = _clean_text(soup.get_text(" ", strip=True))
    json_ld = _extract_json_ld(soup)
    product_data = {}
    if json_ld:
        product = json_ld[0]
        product_data = {
            "name": product.get("name"),
            "description": product.get("description"),
            "image": product.get("image"),
            "brand": product.get("brand"),
            "offers": product.get("offers"),
            "aggregateRating": product.get("aggregateRating"),
        }

    return {
        "url": str(response.url),
        "title": title,
        "description": description,
        "og_image": og_image,
        "text_excerpt": text[:20000],
        "json_ld": product_data,
        "html": html,
        "content_type": response.headers.get("content-type", ""),
    }


def _snapshot_dir(competitor_id: str, snapshot_id: str) -> Path:
    path = settings.storage_dir / "competitors" / safe_name(competitor_id) / safe_name(snapshot_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _download_image(url: str, path: Path) -> bool:
    try:
        with httpx.Client(timeout=settings.request_timeout, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                return False
            if len(response.content) > settings.max_image_mb * 1024 * 1024:
                return False
            path.write_bytes(response.content)
            return True
    except Exception:
        return False


def collect_competitor(db: Session, competitor_id: str) -> CompetitorSnapshot:
    competitor = db.get(Competitor, competitor_id)
    if not competitor:
        raise ValueError("竞品不存在")

    snapshot = CompetitorSnapshot(
        id=new_id("CS"),
        competitor_id=competitor.id,
        source_type="public_page",
        status="collecting",
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)

    directory = _snapshot_dir(competitor.id, snapshot.id)
    try:
        data = fetch_public_page(competitor.url)
        raw_path = directory / "page.html"
        raw_path.write_text(data.pop("html"), encoding="utf-8")
        snapshot.raw_path = str(raw_path.resolve())
        snapshot.data = data
        snapshot.status = "collected"
        competitor.status = "collected"

        image_url = data.get("og_image") or ""
        if image_url:
            image_path = directory / "og_image.jpg"
            if _download_image(image_url, image_path):
                db.add(CompetitorAsset(
                    id=new_id("CA"),
                    snapshot_id=snapshot.id,
                    kind="og_image",
                    path=str(image_path.resolve()),
                    meta={"source_url": image_url},
                ))
        db.commit()
    except Exception as exc:
        snapshot.status = "needs_manual"
        snapshot.data = {"error": str(exc), "url": competitor.url}
        competitor.status = "needs_manual"
        db.commit()
    return snapshot


def add_manual_snapshot(
    db: Session,
    competitor_id: str,
    files: list[tuple[str, bytes, str]],
    notes: str = "",
) -> CompetitorSnapshot:
    competitor = db.get(Competitor, competitor_id)
    if not competitor:
        raise ValueError("竞品不存在")
    snapshot = CompetitorSnapshot(
        id=new_id("CS"),
        competitor_id=competitor.id,
        source_type="manual_upload",
        status="collected",
        data={"notes": notes, "url": competitor.url},
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    directory = _snapshot_dir(competitor.id, snapshot.id)
    for filename, content, mime in files:
        path = directory / safe_name(filename)
        path.write_bytes(content)
        db.add(CompetitorAsset(
            id=new_id("CA"),
            snapshot_id=snapshot.id,
            kind="manual_image" if mime.startswith("image/") else "manual_file",
            path=str(path.resolve()),
            meta={"filename": filename, "mime": mime, "size": len(content)},
        ))
    competitor.status = "collected"
    db.commit()
    return snapshot


def public_url_is_supported(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
