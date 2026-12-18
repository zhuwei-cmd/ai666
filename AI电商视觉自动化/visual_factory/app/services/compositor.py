from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import settings


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        settings.font_path,
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _contain(product: Image.Image, max_width: int, max_height: int) -> Image.Image:
    ratio = min(max_width / product.width, max_height / product.height)
    return product.resize((int(product.width * ratio), int(product.height * ratio)), Image.Resampling.LANCZOS)


def composite_product(
    background_path: str,
    product_path: str,
    output_path: str,
    size: tuple[int, int] = (800, 800),
    copy: dict | None = None,
    info_bar: str = "",
) -> str:
    copy = copy or {}
    width, height = size
    background = Image.open(background_path).convert("RGBA")
    background = _contain(background, width, height)
    canvas = Image.new("RGBA", size, "#ffffff")
    canvas.alpha_composite(background, ((width - background.width) // 2, (height - background.height) // 2))

    product = Image.open(product_path).convert("RGBA")
    product = _contain(product, int(width * 0.34), int(height * 0.58))
    product_x = int(width * 0.56)
    product_y = int(height * 0.24)
    canvas.alpha_composite(product, (product_x, product_y))

    draw = ImageDraw.Draw(canvas)
    title_font = _load_font(max(20, width // 28))
    subtitle_font = _load_font(max(14, width // 48))
    bar_font = _load_font(max(13, width // 55))
    margin = int(width * 0.07)
    draw.text((margin, int(height * 0.07)), str(copy.get("title", "")), font=title_font, fill="#0f172a")
    draw.text((margin, int(height * 0.14)), str(copy.get("subtitle", "")), font=subtitle_font, fill="#475569")

    if info_bar:
        bar_y = int(height * 0.84)
        draw.rounded_rectangle(
            (margin, bar_y, width - margin, bar_y + int(height * 0.09)),
            radius=12,
            fill="#eef2ff",
            outline="#c7d2fe",
            width=1,
        )
        draw.text((width // 2, bar_y + int(height * 0.045)), info_bar, font=bar_font, fill="#3730a3", anchor="mm")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(output, quality=95)
    return str(output.resolve())
