from pathlib import Path

from sqlalchemy.orm import Session

from app.models import Asset, GenerationJob, ImageSpec, Project
from app.schemas import BlenderJobCreate
from app.services.files import ensure_subdir
from app.services.ids import new_id


BLENDER_PIPELINE_STAGES = [
    {"stage": 1, "name": "模型接入", "output": "原始模型资产", "check": "来源、版本、坐标单位明确"},
    {"stage": 2, "name": "几何整理", "output": "标准化模型", "check": "无破面、比例正确、结构可辨识"},
    {"stage": 3, "name": "材质制作", "output": "PBR材质库", "check": "与实物颜色和质感一致"},
    {"stage": 4, "name": "相机灯光", "output": "相机与灯光预设", "check": "产品突出、阴影合理、系列统一"},
    {"stage": 5, "name": "渲染预设", "output": "标准渲染资产", "check": "尺寸、背景、透明度符合用途"},
    {"stage": 6, "name": "资产质检", "output": "审核记录", "check": "无结构错误、无穿模、无错误反光"},
    {"stage": 7, "name": "资产入库", "output": "可复用资产", "check": "绑定产品、SKU、角度、用途与版本"},
]

BLENDER_ASSET_TYPES = [
    {"type": "transparent_product", "name": "透明底产品渲染", "usage": "AI场景合成、主图、卖点图"},
    {"type": "multi_angle", "name": "多角度渲染", "usage": "详情页、结构说明、参考图"},
    {"type": "turntable", "name": "转台序列", "usage": "详情动效、视频、广告素材"},
    {"type": "exploded_view", "name": "爆炸图", "usage": "杯盖、密封圈、吸管、结构信任"},
    {"type": "material_detail", "name": "材质特写", "usage": "金属、硅胶、涂层、工艺"},
    {"type": "packaging", "name": "包装与礼盒渲染", "usage": "礼赠场景、套装、SKU变体"},
    {"type": "scene_prop", "name": "3D道具与场景块", "usage": "为AI场景提供一致性参考"},
]

BLENDER_REVIEW_CHECKLIST = [
    "模型比例、尺度与结构正确",
    "法线、拓扑、UV与材质无异常",
    "品牌色、金属度、粗糙度与实物一致",
    "杯盖、吸管、密封圈、Logo等关键结构无错误",
    "相机角度符合图片角色",
    "灯光、阴影、反光自然且系列统一",
    "透明底、背景、输出尺寸符合后续合成需求",
    "无穿模、破面、穿帮、错误文字和错误配件",
    "资产已绑定产品、SKU、用途与版本",
]


def get_methodology() -> dict:
    return {
        "pipeline_stages": BLENDER_PIPELINE_STAGES,
        "asset_types": BLENDER_ASSET_TYPES,
        "review_checklist": BLENDER_REVIEW_CHECKLIST,
        "integration_rule": "Blender负责确定性3D资产，AI负责探索性场景，真实产品资产负责终稿保真。",
    }


def create_blender_jobs(db: Session, project_id: str, payload: BlenderJobCreate) -> list[GenerationJob]:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    query = db.query(ImageSpec).filter(ImageSpec.project_id == project_id)
    if payload.image_spec_ids:
        query = query.filter(ImageSpec.id.in_(payload.image_spec_ids))
    specs = query.order_by(ImageSpec.image_no).all()
    if not specs:
        raise ValueError("没有图片规格，请先生成视觉 Brief")
    if payload.template_path and not Path(payload.template_path).exists():
        raise ValueError("Blender 模板文件不存在")
    if payload.model_path and not Path(payload.model_path).exists():
        raise ValueError("Blender 模型文件不存在")

    outputs = [item.model_dump() for item in payload.outputs] if payload.outputs else [
        {"name": "透明底主图", "asset_type": "transparent_product", "width": 800, "height": 800, "samples": 64, "camera": "", "engine": "CYCLES"}
    ]
    references = [
        asset.path
        for asset in db.query(Asset).filter(Asset.project_id == project_id).all()
        if asset.kind in {"hero", "reference", "detail", "packaging", "blender_model", "blender_render"}
    ]
    if payload.model_path:
        references.insert(0, payload.model_path)

    jobs = []
    for spec in specs:
        for output in outputs:
            job_id = new_id("J")
            output_dir = ensure_subdir(project_id, f"09_生成候选/{job_id}")
            request = {
                "prompt": (
                    f"使用Blender模板为{project.name}输出{output['name']}。"
                    f"资产类型：{output['asset_type']}。"
                    "必须保持真实产品结构、比例、材质、品牌色与Logo，不新增或删改功能。"
                ),
                "negative_prompt": "不得改变产品结构；不得增加不存在的配件；不得出现穿模、破面和错误反光。",
                "reference_assets": references,
                "width": output["width"],
                "height": output["height"],
                "seed": None,
                "count": 1,
                "mode": "blender_render",
                "extra_params": {
                    "title": output["name"],
                    "subtitle": spec.message,
                    "pipeline_stage": "render_preset",
                    "asset_type": output["asset_type"],
                    "samples": output["samples"],
                    "camera": output["camera"],
                    "engine": output["engine"],
                    "template_path": payload.template_path,
                    "model_path": payload.model_path,
                    "render_script_path": payload.render_script_path,
                    "notes": payload.notes,
                },
            }
            job = GenerationJob(
                id=job_id,
                project_id=project_id,
                image_spec_id=spec.id,
                generator=payload.generator,
                request=request,
                status="queued",
            )
            db.add(job)
            jobs.append(job)
    db.commit()
    return jobs
