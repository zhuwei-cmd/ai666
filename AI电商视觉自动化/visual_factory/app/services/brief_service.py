import csv
from pathlib import Path
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy.orm import Session

from app.models import ImageSpec, Insight, Project
from app.services.competitor_analyzer import summarize_for_prompt
from app.services.files import ensure_subdir
from app.services.ids import new_id
from app.services.project_service import is_children_cup


TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "templates"


def _default_specs() -> list[dict]:
    path = TEMPLATE_DIR / "image_matrix.csv"
    specs = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            row["audience"] = [item for item in row["audience"].split(";") if item]
            row["copy"] = {"title": row["copy"].split(";")[0], "subtitle": row["copy"].split(";")[-1]}
            specs.append(row)
    return specs


def _catalog_specs(project: Project) -> list[dict]:
    rows = [
        ("商品主图", "是什么商品", project.name, "产品正面，品牌完整露出"),
        ("外观对照", "不同角度是什么样", "外观实拍", "同尺度展示正面与侧面"),
        ("细节特写", "细节如何", "局部细节", "实拍局部放大"),
        ("使用展示", "如何使用", "使用示意", "真实使用场景"),
        ("整体展示", "整体比例如何", "整体外观", "保留产品完整轮廓"),
        ("包装展示", "包装是什么样", "包装实拍", "外包装多角度陈列"),
        ("规格说明", "规格如何选择", "规格信息", "只排入已确认的参数"),
        ("订购说明", "实际包含哪些物品", "订购信息", "按实售选项核对数量"),
    ]
    return [
        dict(image_no=f"{no:02d}", role=role, audience=["买家"], question=question,
             message=message, scene=scene, composition=scene,
             copy={"title": message, "subtitle": ""}, proof="实拍或已确认资料", platform_size="800x800")
        for no, (role, question, message, scene) in enumerate(rows, 1)
    ]


def _children_cup_specs(project: Project) -> list[dict]:
    facts = project.product_facts or {}
    material = facts.get("材质") or "材质待确认"
    age = facts.get("适用年龄") or "年龄待确认"
    specs = _default_specs()
    custom = {
        "01": {
            "message": "小小探险家的随身能量站",
            "scene": "孩子背好书包，拿着保温杯准备出门",
            "composition": "产品位于右侧视觉中心，孩子侧身或背影，左上留白",
            "copy": {"title": project.name, "subtitle": "小小探险家的随身能量站"},
        },
        "02": {
            "message": f"{material}，把可靠装进孩子的日常",
            "scene": "金属杯身与杯口真实特写",
            "composition": "左侧产品局部，右侧材质信息条",
            "copy": {"title": material, "subtitle": "真实材质，清晰可见"},
        },
        "04": {
            "message": "教室里的能量补给",
            "scene": "课桌一角，水杯、书本、画笔与小书包",
            "composition": "产品前景，室内环境后景",
            "copy": {"title": "课堂小伙伴", "subtitle": "每天都愿意带"},
        },
        "05": {
            "message": "户外探索的随身装备",
            "scene": "公园草地或小路，孩子活动后补给",
            "composition": "产品与孩子形成互动，背景轻量故事化",
            "copy": {"title": "出发吧，小小探险家", "subtitle": "室内户外，陪你探索"},
        },
        "07": {
            "message": f"适合{age}，规格清楚不错买",
            "scene": "产品正面加规格信息",
            "composition": "左侧产品，右侧规格表",
            "copy": {"title": "为孩子选对尺寸", "subtitle": f"适用{age}"},
        },
    }
    for spec in specs:
        if spec["image_no"] in custom:
            spec.update(custom[spec["image_no"]])
    return specs


def _positioning(project: Project, insights: list[Insight]) -> tuple[str, str, str, str, str]:
    name = project.name
    if is_children_cup(project):
        return (
            "孩子愿意主动带，父母放心买",
            "小小探险家的随身能量站",
            "可靠金属质感 × 孩子探索欲",
            "这是我的水杯，我要带它一起出发",
            "材质真实、结构清楚、室内外都能用",
        )
    return (
        "清楚回答用户问题，并建立购买信任",
        f"{name}的日常价值被第一眼看见",
        "真实产品 × 清晰场景 × 可见证据",
        "这正是我需要的产品",
        "产品真实、信息清楚、细节可信",
    )


def _wireframe(spec: dict, project_id: str) -> str:
    directory = ensure_subdir(project_id, "06_线框")
    path = directory / f"{spec['image_no']}_{spec['role']}_v01.svg"
    title = spec.get("copy", {}).get("title", spec["role"])
    subtitle = spec.get("copy", {}).get("subtitle", spec["message"])
    variant = int(spec["image_no"]) if str(spec["image_no"]).isdigit() else 1
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="800" viewBox="0 0 800 800">
  <rect width="800" height="800" fill="#f7f8fa"/>
  <rect x="40" y="40" width="720" height="720" fill="#ffffff" stroke="#c8ced8"/>
  <text x="70" y="90" font-family="sans-serif" font-size="30" fill="#1f2937">{escape(str(title))}</text>
  <text x="70" y="125" font-family="sans-serif" font-size="18" fill="#6b7280">{escape(str(subtitle))}</text>
  <rect x="430" y="210" width="230" height="390" rx="28" fill="#eef2f7" stroke="#94a3b8" stroke-dasharray="8 8"/>
  <text x="545" y="395" text-anchor="middle" font-family="sans-serif" font-size="20" fill="#64748b">产品主体</text>
  <rect x="70" y="230" width="300" height="230" fill="#f1f5f9" stroke="#cbd5e1" stroke-dasharray="8 8"/>
  <text x="220" y="350" text-anchor="middle" font-family="sans-serif" font-size="20" fill="#64748b">场景 / 演示</text>
  <rect x="70" y="650" width="660" height="70" rx="10" fill="#eef2ff" stroke="#c7d2fe"/>
  <text x="400" y="692" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#4338ca">{escape(str(spec['message']))}</text>
  <text x="70" y="760" font-family="sans-serif" font-size="14" fill="#94a3b8">图片角色：{spec['role']} · 版式变体 {variant}</text>
</svg>"""
    path.write_text(svg, encoding="utf-8")
    return str(path.resolve())


def generate_brief(db: Session, project_id: str) -> dict:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    insights = db.query(Insight).filter(Insight.project_id == project_id).all()
    specs_data = _children_cup_specs(project) if is_children_cup(project) else _catalog_specs(project)

    # Retain manually authored specs and stable IDs referenced by rules and jobs.
    specs = db.query(ImageSpec).filter_by(project_id=project_id).order_by(ImageSpec.image_no).all()
    by_number = {spec.image_no: spec for spec in specs}
    # A manually authored storyboard owns its complete shot list.
    if specs and not any(spec.wireframe_path for spec in specs):
        specs_data = []
    for data in specs_data:
        spec = by_number.get(data["image_no"])
        if spec is None:
            spec = ImageSpec(id=new_id("IS"), project_id=project_id, **data)
            specs.append(spec)
            db.add(spec)
        elif spec.status != "draft" or not spec.wireframe_path:
            continue
        else:
            for key, value in data.items():
                setattr(spec, key, value)
        spec.wireframe_path = _wireframe(data, project_id)

    positioning, theme, visual, child_message, parent_message = _positioning(project, insights)
    pending = [key for key, value in (project.product_facts or {}).items() if value in ("", None, "待确认", [], {})]
    risks = "、".join(pending) if pending else "发布前核对商品参数与实售规格。"
    design_rules = (
        f"- 核心视觉：{visual}\n"
        "-- 产品必须使用真实产品参考图，不改变结构、颜色与比例。\n"
        "- 一张图只承担一个核心任务。\n"
        "- 标题、参数、Logo、认证信息全部后期排版。\n"
        "- 手机缩略图下产品与标题必须可读。\n"
        "- 竞品只作为市场与视觉参照，不直接复制图片。"
    ).replace("\n--", "\n-")

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("brief.md")
    content = template.render(
        project=project,
        children_cup=is_children_cup(project),
        competitor_summary=summarize_for_prompt(insights),
        positioning=positioning,
        theme=theme,
        child_message=child_message,
        parent_message=parent_message,
        design_rules=design_rules,
        specs=specs,
        risks=risks,
    )
    brief_dir = ensure_subdir(project_id, "03_视觉Brief")
    brief_path = brief_dir / "视觉Brief_v01.md"
    brief_path.write_text(content, encoding="utf-8")
    project.status = "brief_ready"
    db.commit()
    return {"brief_path": str(brief_path.resolve()), "image_spec_count": len(specs)}
