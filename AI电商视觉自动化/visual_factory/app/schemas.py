from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str
    category: str = ""
    platform: str = ""
    goal: str = ""
    price_band: str = ""
    product_facts: dict[str, Any] = Field(default_factory=dict)
    brand_assets: dict[str, Any] = Field(default_factory=dict)
    output_specs: dict[str, Any] = Field(default_factory=dict)
    competitor_criteria: dict[str, Any] = Field(default_factory=dict)


class ProjectRead(ORMModel):
    id: str
    name: str
    category: str
    platform: str
    goal: str
    price_band: str
    status: str
    product_facts: dict
    brand_assets: dict
    output_specs: dict
    competitor_criteria: dict
    created_at: datetime
    updated_at: datetime


class AssetRead(ORMModel):
    id: str
    project_id: str
    kind: str
    filename: str
    path: str
    mime: str
    width: int | None
    height: int | None
    meta: dict
    created_at: datetime


class CompetitorCreate(BaseModel):
    name: str = ""
    url: str
    platform: str = ""
    price: str = ""
    notes: str = ""


class CompetitorRead(ORMModel):
    id: str
    project_id: str
    name: str
    url: str
    platform: str
    price: str
    status: str
    notes: str
    created_at: datetime


class SnapshotRead(ORMModel):
    id: str
    competitor_id: str
    collected_at: datetime
    source_type: str
    status: str
    raw_path: str
    data: dict


class InsightRead(ORMModel):
    id: str
    project_id: str
    source: str
    category: str
    title: str
    detail: str
    evidence: dict
    score: float
    status: str
    created_at: datetime


class ImageSpecCreate(BaseModel):
    image_no: str
    role: str
    audience: list[str] = Field(default_factory=list)
    question: str = ""
    message: str = ""
    scene: str = ""
    composition: str = ""
    copy: dict[str, Any] = Field(default_factory=dict)
    proof: str = ""
    platform_size: str = "800x800"
    status: str = "draft"


class ImageSpecRead(ORMModel):
    id: str
    project_id: str
    image_no: str
    role: str
    audience: list
    question: str
    message: str
    scene: str
    composition: str
    copy: dict
    proof: str
    platform_size: str
    status: str
    wireframe_path: str


class JobCreate(BaseModel):
    image_spec_ids: list[str] = Field(default_factory=list)
    generator: str | None = None
    count: int = 3
    seed: int | None = None
    mode: str = "image_to_image"
    extra_params: dict[str, Any] = Field(default_factory=dict)


class JobRead(ORMModel):
    id: str
    project_id: str
    image_spec_id: str
    generator: str
    request: dict
    status: str
    candidate_paths: list
    selected_path: str
    qc: dict
    error: str
    created_at: datetime
    updated_at: datetime


class ReviewCreate(BaseModel):
    target_type: str
    target_id: str
    reviewer: str = ""
    gate: str = ""
    decision: str
    notes: str = ""


class VisualRuleCreate(BaseModel):
    code: str = ""
    layer: str = "composition"
    statement: str
    rationale: str = ""
    source_insight_ids: list[str] = Field(default_factory=list)
    scope: dict[str, Any] = Field(default_factory=dict)
    status: str = "hypothesis"


class VisualRuleUpdate(BaseModel):
    statement: str | None = None
    rationale: str | None = None
    scope: dict[str, Any] | None = None
    status: str | None = None


class VisualRuleRead(ORMModel):
    id: str
    project_id: str
    code: str
    layer: str
    statement: str
    rationale: str
    source_insight_ids: list
    scope: dict
    status: str
    confidence: float
    evidence: dict
    created_at: datetime
    updated_at: datetime


class RuleApplyCreate(BaseModel):
    rule_ids: list[str] = Field(default_factory=list)
    image_spec_id: str | None = None


class RuleApplyResult(BaseModel):
    applied_count: int
    rule_ids: list[str]
    image_spec_id: str | None


class RuleValidationRead(ORMModel):
    id: str
    project_id: str
    rule_id: str
    verdict: str
    sample_size: int
    metrics: dict
    detail: str
    created_at: datetime


class CompetitorCriteriaUpdate(BaseModel):
    criteria: dict[str, Any] = Field(default_factory=dict)


class MetricCreate(BaseModel):
    image_spec_id: str | None = None
    platform: str = ""
    date: str = ""
    impressions: int = 0
    clicks: int = 0
    conversions: int = 0
    cart_adds: int = 0
    revenue: float = 0.0
    returns: int = 0
    rule_ids: list[str] = Field(default_factory=list)
    notes: str = ""


class ScheduleCreate(BaseModel):
    name: str
    cron: str = "0 9 * * 1"
    competitor_ids: list[str] = Field(default_factory=list)
    enabled: bool = True


class BlenderOutput(BaseModel):
    name: str
    asset_type: str = "transparent_product"
    width: int = 800
    height: int = 800
    samples: int = 64
    camera: str = ""
    engine: str = "CYCLES"


class BlenderJobCreate(BaseModel):
    image_spec_ids: list[str] = Field(default_factory=list)
    generator: str = "blender_render"
    template_path: str = ""
    model_path: str = ""
    render_script_path: str = ""
    outputs: list[BlenderOutput] = Field(default_factory=list)
    notes: str = ""
