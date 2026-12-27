import re
from pathlib import Path

from PIL import Image

from app.config import settings


def safe_name(value: str, fallback: str = "file") -> str:
    value = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "_", value).strip("._")
    return value or fallback


def project_dir(project_id: str) -> Path:
    path = settings.storage_dir / "projects" / safe_name(project_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_subdir(project_id: str, name: str) -> Path:
    path = project_dir(project_id) / safe_name(name)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_upload(project_id: str, subdir: str, filename: str, content: bytes) -> Path:
    directory = ensure_subdir(project_id, subdir)
    target = directory / safe_name(filename)
    path = target
    counter = 1
    while True:
        try:
            with path.open("xb") as output:
                output.write(content)
            return path
        except FileExistsError:
            path = directory / f"{target.stem}_{counter}{target.suffix}"
            counter += 1


def image_info(path: str | Path) -> tuple[int | None, int | None]:
    try:
        with Image.open(path) as image:
            return image.width, image.height
    except Exception:
        return None, None


def read_text(path: str | Path, default: str = "") -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except Exception:
        return default
