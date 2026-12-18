import json
from pathlib import Path

import httpx

from app.adapters.base import GenerationRequest, GenerationResult, ImageGeneratorAdapter


class ComfyUiAdapter(ImageGeneratorAdapter):
    def __init__(self, name: str, config: dict):
        self.name = name
        self.description = config.get("description", "")
        self.base_url = config.get("base_url", "http://127.0.0.1:8188").rstrip("/")
        self.workflow_path = config.get("workflow_path", "")
        self.timeout = int(config.get("timeout", 600))

    def generate(self, request: GenerationRequest) -> GenerationResult:
        if not self.workflow_path:
            return GenerationResult(errors=["ComfyUI workflow_path 未配置"])
        try:
            workflow = json.loads(Path(self.workflow_path).read_text(encoding="utf-8"))
        except Exception as exc:
            return GenerationResult(errors=[f"工作流读取失败: {exc}"])

        prompt_node_id = request.extra_params.get("prompt_node_id")
        negative_node_id = request.extra_params.get("negative_node_id")
        if prompt_node_id and str(prompt_node_id) in workflow:
            workflow[str(prompt_node_id)]["inputs"]["text"] = request.prompt
        if negative_node_id and str(negative_node_id) in workflow:
            workflow[str(negative_node_id)]["inputs"]["text"] = request.negative_prompt

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{self.base_url}/prompt", json={"prompt": workflow})
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            return GenerationResult(errors=[str(exc)])
        return GenerationResult(
            candidates=[],
            metadata={"adapter": self.name, "prompt_id": data.get("prompt_id"), "response": data},
            logs="ComfyUI prompt submitted. 需要通过 history/output 适配器回收文件。",
        )
