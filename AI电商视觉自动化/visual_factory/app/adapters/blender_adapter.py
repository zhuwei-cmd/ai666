import shutil
import subprocess
from pathlib import Path

from app.adapters.base import GenerationRequest, GenerationResult, ImageGeneratorAdapter


class BlenderAdapter(ImageGeneratorAdapter):
    def __init__(self, name: str, config: dict):
        self.name = name
        self.description = config.get("description", "")
        self.executable = config.get("executable", "blender")
        self.template_path = config.get("template_path", "")
        self.render_script_path = config.get("render_script_path", "")
        self.timeout = int(config.get("timeout", 1800))

    def health_check(self) -> bool:
        if not self.template_path or not self.render_script_path:
            return False
        return bool(shutil.which(self.executable) or Path(self.executable).exists())

    def generate(self, request: GenerationRequest) -> GenerationResult:
        template_path = request.extra_params.get("template_path") or self.template_path
        render_script_path = request.extra_params.get("render_script_path") or self.render_script_path
        executable_exists = bool(shutil.which(self.executable) or Path(self.executable).exists())
        if not executable_exists or not template_path or not render_script_path:
            return GenerationResult(errors=["Blender 可执行文件、模板或渲染脚本未正确配置"])
        output_dir = Path(request.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        samples = str(request.extra_params.get("samples", 64))
        command = [
            self.executable,
            "-b",
            str(template_path),
            "-P",
            str(render_script_path),
            "--",
            "--output-dir",
            str(output_dir),
            "--width",
            str(request.width),
            "--height",
            str(request.height),
            "--samples",
            samples,
            "--engine",
            str(request.extra_params.get("engine", "CYCLES")),
            "--camera",
            str(request.extra_params.get("camera", "")),
        ]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except Exception as exc:
            return GenerationResult(errors=[str(exc)])
        logs = (completed.stdout or "") + (completed.stderr or "")
        if completed.returncode != 0:
            return GenerationResult(logs=logs, errors=[f"Blender exit code {completed.returncode}"])
        candidates = sorted(
            str(path.resolve())
            for path in output_dir.iterdir()
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".exr"}
        )
        return GenerationResult(
            candidates=candidates,
            metadata={"adapter": self.name, "samples": samples, "template": str(template_path)},
            logs=logs[-4000:],
        )
