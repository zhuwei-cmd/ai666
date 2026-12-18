import subprocess
from pathlib import Path

from app.adapters.base import GenerationRequest, GenerationResult, ImageGeneratorAdapter


class CliAdapter(ImageGeneratorAdapter):
    def __init__(self, name: str, config: dict):
        self.name = name
        self.description = config.get("description", "")
        self.command = config.get("command", [])
        self.args = config.get("args", [])
        self.timeout = int(config.get("timeout", 600))

    def generate(self, request: GenerationRequest) -> GenerationResult:
        if not self.command:
            return GenerationResult(errors=["CLI command 未配置"])
        values = {
            "prompt": request.prompt,
            "negative_prompt": request.negative_prompt,
            "output_dir": request.output_dir,
            "width": str(request.width),
            "height": str(request.height),
            "count": str(request.count),
            "seed": str(request.seed or ""),
            "reference_assets": ",".join(request.reference_assets),
            **{key: str(value) for key, value in request.extra_params.items()},
        }
        args = [str(item).format(**values) for item in self.args]
        Path(request.output_dir).mkdir(parents=True, exist_ok=True)
        try:
            completed = subprocess.run(
                self.command + args,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except Exception as exc:
            return GenerationResult(errors=[str(exc)])
        logs = (completed.stdout or "") + (completed.stderr or "")
        if completed.returncode != 0:
            return GenerationResult(logs=logs, errors=[f"CLI exit code {completed.returncode}"])
        candidates = sorted(
            str(path.resolve())
            for path in Path(request.output_dir).iterdir()
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}
        )
        return GenerationResult(candidates=candidates, metadata={"adapter": self.name}, logs=logs)
