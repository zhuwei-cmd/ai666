import json
from pathlib import Path

from PIL import Image

from app.config import settings


def load_platform_specs() -> dict:
    if not settings.platform_config.exists():
        return {}
    return json.loads(settings.platform_config.read_text(encoding="utf-8"))


def export_image(source_path: str, output_path: str, width: int, height: int, fmt: str = "JPEG", max_kb: int = 0) -> str:
    image = Image.open(source_path).convert("RGB")
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    quality = 92
    image.save(output, format=fmt, quality=quality)
    if max_kb and output.stat().st_size > max_kb * 1024:
        quality = 80
        image.save(output, format=fmt, quality=quality)
    return str(output.resolve())
