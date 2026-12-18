from pathlib import Path
from xml.sax.saxutils import escape

from app.adapters.base import GenerationRequest, GenerationResult, ImageGeneratorAdapter


class MockAdapter(ImageGeneratorAdapter):
    name = "mock"
    description = "生成线框占位候选，用于验证任务链路"

    def generate(self, request: GenerationRequest) -> GenerationResult:
        output_dir = Path(request.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        candidates = []
        for index in range(max(1, request.count)):
            path = output_dir / f"{request.job_id}_candidate_{index + 1:02d}.svg"
            title = request.extra_params.get("title", "产品主视觉")
            subtitle = request.extra_params.get("subtitle", request.prompt[:80])
            svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{request.width}" height="{request.height}" viewBox="0 0 {request.width} {request.height}">
  <rect width="100%" height="100%" fill="#f8fafc"/>
  <rect x="5%" y="5%" width="90%" height="90%" fill="#ffffff" stroke="#cbd5e1"/>
  <text x="8%" y="12%" font-family="sans-serif" font-size="{max(18, request.width // 28)}" fill="#0f172a">{escape(title)}</text>
  <text x="8%" y="18%" font-family="sans-serif" font-size="{max(12, request.width // 48)}" fill="#64748b">{escape(subtitle)}</text>
  <rect x="52%" y="28%" width="30%" height="48%" rx="24" fill="#e2e8f0" stroke="#94a3b8" stroke-dasharray="8 8"/>
  <text x="67%" y="53%" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#64748b">产品占位</text>
  <rect x="8%" y="30%" width="36%" height="38%" fill="#f1f5f9" stroke="#cbd5e1" stroke-dasharray="8 8"/>
  <text x="26%" y="50%" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#64748b">场景占位</text>
  <text x="8%" y="90%" font-family="sans-serif" font-size="14" fill="#94a3b8">Mock candidate {index + 1} / seed {request.seed or 'auto'}</text>
</svg>"""
            path.write_text(svg, encoding="utf-8")
            candidates.append(str(path.resolve()))
        return GenerationResult(
            candidates=candidates,
            metadata={"adapter": self.name, "mode": request.mode, "seed": request.seed},
            logs="Mock generation completed.",
        )
