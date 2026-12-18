from pathlib import Path

import httpx

from app.adapters.base import GenerationRequest, GenerationResult, ImageGeneratorAdapter
from app.config import settings


class HttpAdapter(ImageGeneratorAdapter):
    def __init__(self, name: str, config: dict):
        self.name = name
        self.description = config.get("description", "")
        self.url = config.get("url", "")
        self.method = config.get("method", "POST").upper()
        self.headers = config.get("headers", {})
        self.timeout = int(config.get("timeout", 600))

    def generate(self, request: GenerationRequest) -> GenerationResult:
        if not self.url:
            return GenerationResult(errors=["HTTP url 未配置"])
        payload = {
            "job_id": request.job_id,
            "prompt": request.prompt,
            "negative_prompt": request.negative_prompt,
            "reference_assets": request.reference_assets,
            "width": request.width,
            "height": request.height,
            "seed": request.seed,
            "count": request.count,
            "mode": request.mode,
            "output_dir": request.output_dir,
            **request.extra_params,
        }
        Path(request.output_dir).mkdir(parents=True, exist_ok=True)
        try:
            with httpx.Client(timeout=self.timeout, headers=self.headers) as client:
                response = client.request(self.method, self.url, json=payload)
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            return GenerationResult(errors=[str(exc)])
        raw_candidates = data.get("candidates", data.get("images", []))
        candidates = [str(item) for item in raw_candidates if isinstance(item, str)]
        return GenerationResult(
            candidates=candidates,
            metadata={"adapter": self.name, "response": data},
            logs="HTTP generation completed.",
        )
