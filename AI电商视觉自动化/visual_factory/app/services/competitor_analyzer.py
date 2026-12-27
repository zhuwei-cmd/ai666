from collections import Counter
from statistics import mean

from PIL import Image, ImageStat
from sqlalchemy.orm import Session

from app.models import Competitor, CompetitorAsset, CompetitorSnapshot, Insight, Project
from app.services.project_service import is_children_cup
from app.services.ids import new_id


THEME_KEYWORDS = {
    "材质信任": ["316", "不锈钢", "食品接触", "材质", "母婴级", "无味"],
    "安全结构": ["防漏", "防呛", "锁扣", "安全", "密封", "圆润"],
    "保温性能": ["保温", "保冷", "时长", "小时", "温度"],
    "清洁维护": ["可拆洗", "清洗", "清洁", "无异味", "死角"],
    "便携场景": ["上学", "户外", "公园", "书包", "出行", "便携", "轻便"],
    "童趣设计": ["卡通", "角色", "儿童", "孩子", "探险", "可爱", "贴纸"],
    "规格适配": ["容量", "ml", "毫升", "年龄", "尺寸", "适用"],
    "礼赠价值": ["礼盒", "送礼", "礼物", "包装", "套装"],
}


def _snapshot_text(snapshot: CompetitorSnapshot) -> str:
    data = snapshot.data or {}
    parts = [
        str(data.get("title", "")),
        str(data.get("description", "")),
        str(data.get("text_excerpt", "")),
        str(data.get("json_ld", "")),
    ]
    return " ".join(parts).lower()


def _image_stats(path: str) -> dict:
    try:
        with Image.open(path) as image:
            rgb = image.convert("RGB")
            stat = ImageStat.Stat(rgb.resize((64, 64)))
            return {
                "width": image.width,
                "height": image.height,
                "aspect_ratio": round(image.width / max(image.height, 1), 3),
                "mean_rgb": [round(v, 1) for v in stat.mean],
            }
    except Exception:
        return {}


def analyze_project_competitors(db: Session, project_id: str) -> list[Insight]:
    competitors = db.query(Competitor).filter(Competitor.project_id == project_id).all()
    snapshots = (
        db.query(CompetitorSnapshot)
        .join(Competitor, CompetitorSnapshot.competitor_id == Competitor.id)
        .filter(Competitor.project_id == project_id)
        .all()
    )
    assets = (
        db.query(CompetitorAsset)
        .join(CompetitorSnapshot, CompetitorAsset.snapshot_id == CompetitorSnapshot.id)
        .join(Competitor, CompetitorSnapshot.competitor_id == Competitor.id)
        .filter(Competitor.project_id == project_id)
        .all()
    )

    db.query(Insight).filter(Insight.project_id == project_id, Insight.source == "competitor").delete()
    insights: list[Insight] = []

    def add(category: str, title: str, detail: str, evidence: dict, score: float = 0.5) -> None:
        insights.append(Insight(
            id=new_id("I"),
            project_id=project_id,
            source="competitor",
            category=category,
            title=title,
            detail=detail,
            evidence=evidence,
            score=score,
            status="draft",
        ))

    add(
        "样本覆盖",
        "竞品样本覆盖",
        f"当前项目共有 {len(competitors)} 个竞品、{len(snapshots)} 个快照、{len(assets)} 个竞品素材。",
        {"competitors": len(competitors), "snapshots": len(snapshots), "assets": len(assets)},
        0.9,
    )

    combined_text = " ".join(_snapshot_text(snapshot) for snapshot in snapshots)
    theme_counts = {}
    project = db.get(Project, project_id)
    themes = THEME_KEYWORDS if project and is_children_cup(project) else {
        "外观": ["外观", "颜色", "配色"], "规格": ["规格", "尺寸", "型号"],
        "包装": ["包装", "盒装", "整箱"], "采购": ["起订", "批发", "发货"],
    }
    for theme, words in themes.items():
        count = sum(combined_text.count(word.lower()) for word in words)
        theme_counts[theme] = count
        if count:
            add(
                "卖点主题",
                f"竞品普遍强调：{theme}",
                f"在采集到的竞品文本中，{theme}相关关键词出现 {count} 次。",
                {"theme": theme, "keyword_hits": count},
                min(0.95, 0.45 + count / 20),
            )

    missing = [theme for theme, count in theme_counts.items() if count == 0]
    if missing and combined_text.strip():
        add(
            "差异化机会",
            "竞品覆盖较少的表达主题",
            "以下主题在当前样本中出现较少，可作为待验证的差异化方向：" + "、".join(missing),
            {"missing_themes": missing},
            0.75,
        )

    image_stats = [_image_stats(asset.path) for asset in assets]
    image_stats = [item for item in image_stats if item]
    if image_stats:
        avg_aspect = mean(item["aspect_ratio"] for item in image_stats)
        add(
            "视觉结构",
            "竞品素材画幅特征",
            f"竞品素材平均宽高比为 {avg_aspect:.2f}，可用于判断主图与详情页的构图偏好。",
            {"average_aspect_ratio": round(avg_aspect, 3), "sample_count": len(image_stats)},
            0.6,
        )

    platforms = Counter(item.platform or "未标注" for item in competitors)
    if platforms:
        add(
            "渠道结构",
            "竞品平台分布",
            "、".join(f"{name} {count} 个" for name, count in platforms.items()),
            {"platforms": dict(platforms)},
            0.7,
        )

    db.add_all(insights)
    db.commit()
    return insights


def summarize_for_prompt(insights: list[Insight], limit: int = 12) -> str:
    lines = []
    for insight in sorted(insights, key=lambda item: item.score, reverse=True)[:limit]:
        lines.append(f"- [{insight.category}] {insight.title}：{insight.detail}")
    return "\n".join(lines) if lines else "- 暂无竞品洞察，先使用品类通用模板。"
