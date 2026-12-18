from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class GenerationRequest:
    job_id: str
    prompt: str
    negative_prompt: str = ""
    reference_assets: list[str] = field(default_factory=list)
    width: int = 800
    height: int = 800
    seed: int | None = None
    count: int = 1
    output_dir: str = ""
    mode: str = "image_to_image"
    extra_params: dict[str, Any] = field(default_factory=dict)


@dataclass
class GenerationResult:
    candidates: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    logs: str = ""
    errors: list[str] = field(default_factory=list)


class ImageGeneratorAdapter(ABC):
    name: str
    description: str = ""

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResult:
        raise NotImplementedError

    def health_check(self) -> bool:
        return True
