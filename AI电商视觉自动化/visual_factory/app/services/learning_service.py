from sqlalchemy.orm import Session

from app.models import Insight, Metric, Project, RuleValidation, VisualRule
from app.services.ids import new_id
from app.services.rule_service import validate_rules


def generate_learning_report(db: Session, project_id: str) -> dict:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    metrics = db.query(Metric).filter(Metric.project_id == project_id).all()
    if not metrics:
        return {"project_id": project_id, "metric_count": 0, "message": "暂无数据指标"}

    impressions = sum(item.impressions for item in metrics)
    clicks = sum(item.clicks for item in metrics)
    conversions = sum(item.conversions for item in metrics)
    cart_adds = sum(item.cart_adds for item in metrics)
    returns = sum(item.returns for item in metrics)
    revenue = sum(item.revenue for item in metrics)
    ctr = clicks / impressions if impressions else 0
    cvr = conversions / clicks if clicks else 0
    cart_rate = cart_adds / clicks if clicks else 0
    return_rate = returns / conversions if conversions else 0

    insight = Insight(
        id=new_id("I"),
        project_id=project_id,
        source="performance",
        category="数据复盘",
        title="视觉数据表现摘要",
        detail=(
            f"曝光 {impressions}，点击 {clicks}，点击率 {ctr:.2%}；"
            f"转化 {conversions}，点击转化率 {cvr:.2%}；"
            f"加购率 {cart_rate:.2%}，退货率 {return_rate:.2%}，成交额 {revenue:.2f}。"
        ),
        evidence={
            "impressions": impressions,
            "clicks": clicks,
            "conversions": conversions,
            "ctr": round(ctr, 6),
            "cvr": round(cvr, 6),
            "cart_rate": round(cart_rate, 6),
            "return_rate": round(return_rate, 6),
            "revenue": revenue,
        },
        score=0.95,
        status="draft",
    )
    db.add(insight)
    db.commit()
    return {
        "project_id": project_id,
        "metric_count": len(metrics),
        "impressions": impressions,
        "clicks": clicks,
        "conversions": conversions,
        "ctr": round(ctr, 6),
        "cvr": round(cvr, 6),
        "cart_rate": round(cart_rate, 6),
        "return_rate": round(return_rate, 6),
        "revenue": revenue,
    }


def run_rule_learning(db: Session, project_id: str) -> dict:
    """完整的学习闭环：回流验证规则 → 汇总哪些规则被数据证实。

    这是"自学习"名副其实的部分：先把指标归因到规则，再据结果
    更新规则状态，最后沉淀出可复用与待淘汰的规则清单。
    """
    validations = validate_rules(db, project_id)
    rules = db.query(VisualRule).filter(VisualRule.project_id == project_id).all()
    validated = [item for item in rules if item.status == "validated"]
    rejected = [item for item in rules if item.status == "rejected"]
    pending = [item for item in rules if item.status == "hypothesis"]

    summary = {
        "project_id": project_id,
        "validation_count": len(validations),
        "rule_status": {
            "validated": len(validated),
            "rejected": len(rejected),
            "hypothesis": len(pending),
        },
        "reusable_rules": [
            {"id": item.id, "statement": item.statement, "confidence": item.confidence}
            for item in validated
        ],
        "rejected_rules": [{"id": item.id, "statement": item.statement} for item in rejected],
        "verdicts": [
            {"rule_id": item.rule_id, "verdict": item.verdict, "detail": item.detail}
            for item in validations
        ],
    }
    return summary
