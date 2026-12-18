import re
from pathlib import Path

from PIL import Image, ImageStat


def inspect_candidate(path: str) -> dict:
    file_path = Path(path)
    result = {
        "path": path,
        "exists": file_path.exists(),
        "extension": file_path.suffix.lower(),
        "size_bytes": file_path.stat().st_size if file_path.exists() else 0,
        "width": None,
        "height": None,
        "score": 0.0,
        "issues": [],
    }
    if not file_path.exists():
        result["issues"].append("文件不存在")
        return result
    if result["size_bytes"] < 100:
        result["issues"].append("文件过小")
    try:
        if file_path.suffix.lower() == ".svg":
            text = file_path.read_text(encoding="utf-8")
            width = re.search(r'width="(\d+)"', text)
            height = re.search(r'height="(\d+)"', text)
            result["width"] = int(width.group(1)) if width else None
            result["height"] = int(height.group(1)) if height else None
        else:
            with Image.open(file_path) as image:
                result["width"], result["height"] = image.size
                rgb = image.convert("RGB").resize((64, 64))
                stat = ImageStat.Stat(rgb)
                spread = sum(stat.stddev) / 3
                result["color_spread"] = round(spread, 2)
                if spread < 3:
                    result["issues"].append("画面可能接近纯色")
    except Exception as exc:
        result["issues"].append(f"无法解析图片: {exc}")
    result["score"] = max(0.0, 1.0 - len(result["issues"]) * 0.25)
    return result


def rank_candidates(paths: list[str]) -> list[dict]:
    return sorted((inspect_candidate(path) for path in paths), key=lambda item: item["score"], reverse=True)
