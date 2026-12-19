"""视觉规则库与数据回流验证闭环。

设计原则（对应修正后的五步逻辑）：
- 竞品洞察只生成"待验证假设"，不直接当成有效规则。
- 规则必须应用到具体图片任务，才能被数据归因。
- 上架后的指标回流到规则，判定有效/无效/样本不足，并更新规则状态。
- 只有被数据验证通过的规则，才升级为可复用模板。
"""

from statistics import mean

from sqlalchemy.orm import Session

from app.models import (
    Competitor,
    ImageSpec,
    Insight,
    Metric,
    Project,
    RuleApplication,
    RuleValidation,
    VisualRule,
)
from app.services.ids import new_id

RULE_LAYERS = ["composition", "information_hierarchy", "product_focus", "scene", "copy", "color"]
STATUS_HYPOTHESIS = "hypothesis"
STATUS_VALIDATED = "validated"
STATUS_REJECTED = "rejected"
MIN_SAMPLE_SIZE = 2


def _code(db: Session, project_id: str) -> str:
    count = db.query(VisualRule).filter(VisualRule.project_id == project_id).count()
    return f"VR-{count + 1:03d}"


def generate_rules_from_insights(db: Session, project_id: str) -> list[VisualRule]:
    """把竞品洞察转成待验证的视觉规则假设。

    这一步是"结构化归纳"而非"自学习"——每条规则都带 source_insight_ids
    与 status=hypothesis，明确标记为待验证。
    """
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    insights = (
        db.query(Insight)
        .filter(Insight.project_id == project_id, Insight.source == "competitor")
        .order_by(Insight.score.desc())
        .all()
    )
    if not insights:
        raise ValueError("暂无竞品洞察，请先执行竞品分析")

    existing = {
        (rule.statement, rule.layer)
        for rule in db.query(VisualRule).filter(VisualRule.project_id == project_id).all()
    }
    created: list[VisualRule] = []
    for insight in insights:
        layer = _infer_layer(insight.category)
        if (insight.title, layer) in existing:
            continue
        rule = VisualRule(
            id=new_id("VR"),
            project_id=project_id,
            code=_code(db, project_id),
            layer=layer,
            statement=insight.title,
            rationale=insight.detail,
            source_insight_ids=[insight.id],
            scope={"category": project.category, "platform": project.platform, "price_band": project.price_band},
            status=STATUS_HYPOTHESIS,
            confidence=round(insight.score, 4),
            evidence={"type": "competitor_insight", "score": insight.score},
        )
        db.add(rule)
        created.append(rule)
        existing.add((insight.title, layer))

    db.commit()
    return created


def _infer_layer(category: str) -> str:
    mapping = {
        "视觉结构": "composition",
        "版式": "composition",
        "信息层级": "information_hierarchy",
        "产品展示": "product_focus",
        "场景": "scene",
        "文案": "copy",
        "色彩": "color",
    }
    return next((value for key, value in mapping.items() if key in category), "composition")


def list_rules(db: Session, project_id: str) -> list[VisualRule]:
    return db.query(VisualRule).filter(VisualRule.project_id == project_id).order_by(VisualRule.created_at).all()


def create_rule(db: Session, project_id: str, payload) -> VisualRule:
    """手动新增一条视觉规则假设。"""
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    rule = VisualRule(
        id=new_id("VR"),
        project_id=project_id,
        code=payload.code or _code(db, project_id),
        layer=payload.layer,
        statement=payload.statement,
        rationale=payload.rationale,
        source_insight_ids=payload.source_insight_ids,
        scope=payload.scope,
        status=payload.status or STATUS_HYPOTHESIS,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def update_rule(db: Session, project_id: str, rule_id: str, payload) -> VisualRule:
    rule = db.get(VisualRule, rule_id)
    if not rule or rule.project_id != project_id:
        raise ValueError("规则不存在")
    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"] not in {
        STATUS_HYPOTHESIS, STATUS_VALIDATED, STATUS_REJECTED
    }:
        raise ValueError("规则状态只能是 hypothesis / validated / rejected")
    for key, value in data.items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    return rule


def apply_rules(db: Session, project_id: str, rule_ids: list[str], image_spec_id: str | None = None) -> list[RuleApplication]:
    """记录本次生成实际采用了哪些规则，供后续数据归因。"""
    specs = db.query(ImageSpec).filter(ImageSpec.project_id == project_id).all()
    if image_spec_id:
        specs = [item for item in specs if item.id == image_spec_id]
        if not specs:
            raise ValueError("图片规格不存在")
    allowed = {item.id for item in specs}
    applications: list[RuleApplication] = []
    for rule_id in rule_ids:
        rule = db.get(VisualRule, rule_id)
        if not rule or rule.project_id != project_id:
            raise ValueError(f"规则不存在：{rule_id}")
        for spec in specs:
            existing = (
                db.query(RuleApplication)
                .filter(
                    RuleApplication.rule_id == rule_id,
                    RuleApplication.image_spec_id == spec.id,
                )
                .first()
            )
            if existing:
                continue
            application = RuleApplication(
                id=new_id("RA"),
                project_id=project_id,
                rule_id=rule_id,
                image_spec_id=spec.id,
            )
            db.add(application)
            applications.append(application)
    db.commit()
    return applications


def _project_baseline(metrics: list[Metric]) -> dict:
    impressions = sum(item.impressions for item in metrics)
    clicks = sum(item.clicks for item in metrics)
    conversions = sum(item.conversions for item in metrics)
    return {
        "ctr": clicks / impressions if impressions else 0.0,
        "cvr": conversions / clicks if clicks else 0.0,
    }


def validate_rules(db: Session, project_id: str) -> list[RuleValidation]:
    """数据回流验证：把指标按规则分组，与项目基线对比，判定规则是否成立。

    这是整套系统里唯一产生"学习"的环节：只有被数据验证的规则
    才会升级为 validated，样本不足的保持 hypothesis，表现差的标记 rejected。
    """
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    metrics = db.query(Metric).filter(Metric.project_id == project_id).all()
    if not metrics:
        raise ValueError("暂无回流数据，请先录入上架后的指标")

    rules = db.query(VisualRule).filter(VisualRule.project_id == project_id).all()
    baseline = _project_baseline(metrics)

    db.query(RuleValidation).filter(RuleValidation.project_id == project_id).delete()
    results: list[RuleValidation] = []
    for rule in rules:
        # 数据直接通过 Metric.rule_ids 归因到规则，避免依赖 image_spec 中间层。
        rule_metrics = [item for item in metrics if rule.id in (item.rule_ids or [])]
        sample_size = len(rule_metrics)
        impressions = sum(item.impressions for item in rule_metrics)
        clicks = sum(item.clicks for item in rule_metrics)
        conversions = sum(item.conversions for item in rule_metrics)
        ctr = clicks / impressions if impressions else 0.0
        cvr = conversions / clicks if clicks else 0.0

        if sample_size < MIN_SAMPLE_SIZE or impressions == 0:
            verdict = "inconclusive"
            detail = f"样本不足（{sample_size} 条指标记录），规则保持待验证状态。"
        else:
            ctr_lift = ctr - baseline["ctr"]
            verdict = STATUS_VALIDATED if ctr_lift >= 0 else STATUS_REJECTED
            detail = (
                f"该规则覆盖 {sample_size} 条指标、{impressions} 次曝光；"
                f"CTR {ctr:.2%} vs 项目基线 {baseline['ctr']:.2%}（{'提升' if ctr_lift >= 0 else '下降'} {abs(ctr_lift):.2%}），"
                f"CVR {cvr:.2%}。据此判定为{'有效' if verdict == STATUS_VALIDATED else '无效'}。"
            )
            rule.status = verdict
            rule.confidence = round(min(1.0, rule.confidence + (0.1 if verdict == STATUS_VALIDATED else -0.1)), 4)
            rule.evidence = {
                "type": "performance_validation",
                "ctr": round(ctr, 6),
                "cvr": round(cvr, 6),
                "baseline_ctr": round(baseline["ctr"], 6),
                "sample_size": sample_size,
            }

        validation = RuleValidation(
            id=new_id("RV"),
            project_id=project_id,
            rule_id=rule.id,
            verdict=verdict,
            sample_size=sample_size,
            metrics={
                "impressions": impressions,
                "clicks": clicks,
                "conversions": conversions,
                "ctr": round(ctr, 6),
                "cvr": round(cvr, 6),
                "baseline_ctr": round(baseline["ctr"], 6),
            },
            detail=detail,
        )
        db.add(validation)
        results.append(validation)

    db.commit()
    return results


def update_competitor_criteria(db: Session, project_id: str, criteria: dict) -> Project:
    """竞品由人定义：录入/更新竞品筛选标准（层级、价位、平台、关键词）。"""
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    project.competitor_criteria = criteria
    db.commit()
    db.refresh(project)
    return project
