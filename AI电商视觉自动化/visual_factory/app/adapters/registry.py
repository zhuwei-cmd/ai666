import json
from pathlib import Path

from app.adapters.base import GenerationRequest, GenerationResult, ImageGeneratorAdapter
from app.adapters.blender_adapter import BlenderAdapter
from app.adapters.cli_adapter import CliAdapter
from app.adapters.comfyui_adapter import ComfyUiAdapter
from app.adapters.http_adapter import HttpAdapter
from app.adapters.mock_adapter import MockAdapter
from app.config import settings


class GeneratorRegistry:
    def __init__(self, config_path: Path | None = None):
        self.config_path = config_path or settings.generator_config
        self.default_name = settings.default_generator
        self.generators: dict[str, ImageGeneratorAdapter] = {}
        self._load()

    def _load(self) -> None:
        if not self.config_path.exists():
            self.generators["mock"] = MockAdapter()
            self.default_name = "mock"
            return
        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.default_name = config.get("default", self.default_name)
        for name, item in config.get("generators", {}).items():
            kind = item.get("type")
            if kind == "mock":
                self.generators[name] = MockAdapter()
            elif kind == "cli":
                self.generators[name] = CliAdapter(name, item)
            elif kind == "http":
                self.generators[name] = HttpAdapter(name, item)
            elif kind == "comfyui":
                self.generators[name] = ComfyUiAdapter(name, item)
            elif kind == "blender":
                self.generators[name] = BlenderAdapter(name, item)

    def get(self, name: str | None = None) -> ImageGeneratorAdapter:
        key = name or self.default_name
        if key not in self.generators:
            raise ValueError(f"生成器不存在: {key}")
        return self.generators[key]

    def generate(self, name: str | None, request: GenerationRequest) -> GenerationResult:
        return self.get(name).generate(request)


_registry: GeneratorRegistry | None = None


def get_registry() -> GeneratorRegistry:
    global _registry
    if _registry is None:
        _registry = GeneratorRegistry()
    return _registry
