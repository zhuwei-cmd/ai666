from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.base import GenerationRequest
from app.adapters.registry import get_registry
from app.config import settings
from app.models import Asset, GenerationJob, ImageSpec, Insight, Project
from app.schemas import JobCreate
from app.services.competitor_analyzer import summarize_for_prompt
from app.services.files import ensure_subdir
from app.services.ids import new_id
from app.services.qc_service import rank_candidates


def _build_prompt(project: Project, spec: ImageSpec, insights: list[Insight]) -> str:
    facts = "；".join(f"{key}: {value}" for key, value in (project.product_facts or {}).items())
    market = summarize_for_prompt(insights, limit=6)
    return (
        f"为{project.name}制作一张电商{spec.role}。"
        f"产品事实：{facts}。"
        f"画面任务：回答“{spec.question}”。"
        f"唯一核心信息：{spec.message}。"
        f"场景：{spec.scene}。"
        f"构图：{spec.composition}。"
        f"市场洞察：{market}。"
        "产品必须严格参考真实产品图，保持结构、颜色、材质与比例，不新增或删改功能。"
        "禁止生成文字、字母、Logo、认证标志、水印和夸张功效。"
    )


def create_jobs(db: Session, project_id: str, payload: JobCreate) -> list[GenerationJob]:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    query = db.query(ImageSpec).filter(ImageSpec.project_id == project_id)
    if payload.image_spec_ids:
        query = query.filter(ImageSpec.id.in_(payload.image_spec_ids))
    specs = query.order_by(ImageSpec.image_no).all()
    if not specs:
        raise ValueError("没有图片规格，请先生成视觉 Brief")

    insights = db.query(Insight).filter(Insight.project_id == project_id).all()
    references = [
        asset.path
        for asset in db.query(Asset).filter(Asset.project_id == project_id).all()
        if asset.kind in {"hero", "reference", "detail", "packaging"}
    ]
    jobs = []
    for spec in specs:
        job_id = new_id("J")
        output_dir = ensure_subdir(project_id, f"09_生成候选/{job_id}")
        generator = payload.generator or settings.default_generator
        prompt = _build_prompt(project, spec, insights)
        job = GenerationJob(
            id=job_id,
            project_id=project_id,
            image_spec_id=spec.id,
            generator=generator,
            request={
                "prompt": prompt,
                "negative_prompt": "不得改变产品结构；不得生成文字、Logo、认证；不得增加不存在的配件；不得出现畸形手部和错误产品结构。",
                "reference_assets": references,
                "width": 800,
                "height": 800,
                "seed": payload.seed,
                "count": payload.count,
                "mode": payload.mode,
                "extra_params": {
                    "title": spec.copy.get("title", spec.role),
                    "subtitle": spec.copy.get("subtitle", spec.message),
                    **payload.extra_params,
                },
            },
            status="queued",
        )
        db.add(job)
        jobs.append(job)
    db.commit()
    return jobs


def run_job(db: Session, job_id: str) -> GenerationJob:
    job = db.get(GenerationJob, job_id)
    if not job:
        raise ValueError("任务不存在")
    if job.status == "running":
        return job
    job.status = "running"
    job.error = ""
    db.commit()

    request_data = dict(job.request or {})
    output_dir = request_data.get("output_dir") or str(ensure_subdir(job.project_id, f"09_生成候选/{job.id}"))
    request = GenerationRequest(
        job_id=job.id,
        prompt=request_data.get("prompt", ""),
        negative_prompt=request_data.get("negative_prompt", ""),
        reference_assets=request_data.get("reference_assets", []),
        width=int(request_data.get("width", 800)),
        height=int(request_data.get("height", 800)),
        seed=request_data.get("seed"),
        count=int(request_data.get("count", 1)),
        output_dir=output_dir,
        mode=request_data.get("mode", "image_to_image"),
        extra_params=request_data.get("extra_params", {}),
    )
    try:
        result = get_registry().generate(job.generator, request)
        job.candidate_paths = result.candidates
        job.qc = {
            "metadata": result.metadata,
            "logs": result.logs[-4000:],
            "ranking": rank_candidates(result.candidates),
        }
        if result.errors:
            job.status = "failed"
            job.error = "；".join(result.errors)
        elif result.candidates:
            job.selected_path = job.qc["ranking"][0]["path"]
            job.status = "completed"
        else:
            job.status = "submitted_external"
    except Exception as exc:
        job.status = "failed"
        job.error = str(exc)
    db.commit()
    db.refresh(job)
    return job


def select_candidate(db: Session, job_id: str, candidate_path: str) -> GenerationJob:
    job = db.get(GenerationJob, job_id)
    if not job:
        raise ValueError("任务不存在")
    if candidate_path not in job.candidate_paths:
        raise ValueError("候选图不属于当前任务")
    job.selected_path = candidate_path
    job.status = "selected"
    db.commit()
    db.refresh(job)
    return job
