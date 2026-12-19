from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import (
    CompetitorCriteriaUpdate,
    RuleApplyCreate,
    RuleApplyResult,
    RuleValidationRead,
    VisualRuleCreate,
    VisualRuleRead,
    VisualRuleUpdate,
)
from app.services.learning_service import run_rule_learning
from app.services.rule_service import (
    apply_rules,
    create_rule,
    generate_rules_from_insights,
    list_rules,
    update_competitor_criteria,
    update_rule,
)

router = APIRouter(prefix="/api/projects/{project_id}", tags=["rules"])


@router.get("/rules", response_model=list[VisualRuleRead])
def get_rules(project_id: str, db: Session = Depends(get_db)):
    return list_rules(db, project_id)


@router.post("/rules", response_model=VisualRuleRead)
def new_rule(project_id: str, payload: VisualRuleCreate, db: Session = Depends(get_db)):
    try:
        return create_rule(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/rules/generate", response_model=list[VisualRuleRead])
def generate_rules(project_id: str, db: Session = Depends(get_db)):
    try:
        return generate_rules_from_insights(db, project_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.patch("/rules/{rule_id}", response_model=VisualRuleRead)
def patch_rule(project_id: str, rule_id: str, payload: VisualRuleUpdate, db: Session = Depends(get_db)):
    try:
        return update_rule(db, project_id, rule_id, payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/rules/apply", response_model=RuleApplyResult)
def apply(project_id: str, payload: RuleApplyCreate, db: Session = Depends(get_db)):
    try:
        applications = apply_rules(db, project_id, payload.rule_ids, payload.image_spec_id)
        return {
            "applied_count": len(applications),
            "rule_ids": payload.rule_ids,
            "image_spec_id": payload.image_spec_id,
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/rules/validations", response_model=list[RuleValidationRead])
def get_validations(project_id: str, db: Session = Depends(get_db)):
    from app.models import RuleValidation

    return (
        db.query(RuleValidation)
        .filter(RuleValidation.project_id == project_id)
        .order_by(RuleValidation.created_at.desc())
        .all()
    )


@router.post("/rules/validate")
def validate(project_id: str, db: Session = Depends(get_db)):
    try:
        return run_rule_learning(db, project_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.put("/competitor-criteria")
def put_competitor_criteria(project_id: str, payload: CompetitorCriteriaUpdate, db: Session = Depends(get_db)):
    try:
        project = update_competitor_criteria(db, project_id, payload.criteria)
        return {"project_id": project.id, "competitor_criteria": project.competitor_criteria}
    except ValueError as exc:
        raise HTTPException(404, str(exc))
