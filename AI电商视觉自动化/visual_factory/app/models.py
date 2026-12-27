from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(120), default="")
    platform: Mapped[str] = mapped_column(String(80), default="")
    goal: Mapped[str] = mapped_column(Text, default="")
    price_band: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(40), default="draft")
    product_facts: Mapped[dict] = mapped_column(JSON, default=dict)
    brand_assets: Mapped[dict] = mapped_column(JSON, default=dict)
    output_specs: Mapped[dict] = mapped_column(JSON, default=dict)
    competitor_criteria: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assets: Mapped[list["Asset"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    competitors: Mapped[list["Competitor"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    image_specs: Mapped[list["ImageSpec"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    jobs: Mapped[list["GenerationJob"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    insights: Mapped[list["Insight"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    rules: Mapped[list["VisualRule"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    metrics: Mapped[list["Metric"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(60), default="reference")
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    path: Mapped[str] = mapped_column(String(1000), nullable=False)
    mime: Mapped[str] = mapped_column(String(120), default="")
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project: Mapped[Project] = relationship(back_populates="assets")


class Competitor(Base):
    __tablename__ = "competitors"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), default="")
    url: Mapped[str] = mapped_column(String(2000), nullable=False)
    platform: Mapped[str] = mapped_column(String(80), default="")
    price: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(40), default="pending")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project: Mapped[Project] = relationship(back_populates="competitors")
    snapshots: Mapped[list["CompetitorSnapshot"]] = relationship(back_populates="competitor", cascade="all, delete-orphan")


class CompetitorSnapshot(Base):
    __tablename__ = "competitor_snapshots"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    competitor_id: Mapped[str] = mapped_column(ForeignKey("competitors.id"), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    source_type: Mapped[str] = mapped_column(String(40), default="public_page")
    status: Mapped[str] = mapped_column(String(40), default="collected")
    raw_path: Mapped[str] = mapped_column(String(1000), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)

    competitor: Mapped[Competitor] = relationship(back_populates="snapshots")
    assets: Mapped[list["CompetitorAsset"]] = relationship(back_populates="snapshot", cascade="all, delete-orphan")


class CompetitorAsset(Base):
    __tablename__ = "competitor_assets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("competitor_snapshots.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(60), default="image")
    path: Mapped[str] = mapped_column(String(1000), nullable=False)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)

    snapshot: Mapped[CompetitorSnapshot] = relationship(back_populates="assets")


class Insight(Base):
    __tablename__ = "insights"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    source: Mapped[str] = mapped_column(String(80), default="competitor")
    category: Mapped[str] = mapped_column(String(80), default="general")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(40), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    project: Mapped[Project] = relationship(back_populates="insights")


class ImageSpec(Base):
    __tablename__ = "image_specs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    image_no: Mapped[str] = mapped_column(String(20), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False)
    audience: Mapped[list] = mapped_column(JSON, default=list)
    question: Mapped[str] = mapped_column(Text, default="")
    message: Mapped[str] = mapped_column(Text, default="")
    scene: Mapped[str] = mapped_column(Text, default="")
    composition: Mapped[str] = mapped_column(Text, default="")
    copy: Mapped[dict] = mapped_column(JSON, default=dict)
    proof: Mapped[str] = mapped_column(Text, default="")
    platform_size: Mapped[str] = mapped_column(String(40), default="800x800")
    status: Mapped[str] = mapped_column(String(40), default="draft")
    wireframe_path: Mapped[str] = mapped_column(String(1000), default="")

    project: Mapped[Project] = relationship(back_populates="image_specs")
    jobs: Mapped[list["GenerationJob"]] = relationship(back_populates="image_spec", cascade="all, delete-orphan")


class GenerationJob(Base):
    __tablename__ = "generation_jobs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    image_spec_id: Mapped[str] = mapped_column(ForeignKey("image_specs.id"), nullable=False)
    generator: Mapped[str] = mapped_column(String(80), nullable=False)
    request: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(40), default="queued")
    candidate_paths: Mapped[list] = mapped_column(JSON, default=list)
    selected_path: Mapped[str] = mapped_column(String(1000), default="")
    qc: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project: Mapped[Project] = relationship(back_populates="jobs")
    image_spec: Mapped[ImageSpec] = relationship(back_populates="jobs")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[str] = mapped_column(String(80), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(120), default="")
    gate: Mapped[str] = mapped_column(String(40), default="")
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Metric(Base):
    __tablename__ = "metrics"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    image_spec_id: Mapped[str] = mapped_column(ForeignKey("image_specs.id"), nullable=True)
    platform: Mapped[str] = mapped_column(String(80), default="")
    date: Mapped[str] = mapped_column(String(20), default="")
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    conversions: Mapped[int] = mapped_column(Integer, default=0)
    cart_adds: Mapped[int] = mapped_column(Integer, default=0)
    revenue: Mapped[float] = mapped_column(Float, default=0.0)
    returns: Mapped[int] = mapped_column(Integer, default=0)
    rule_ids: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")

    project: Mapped[Project] = relationship(back_populates="metrics")


class VisualRule(Base):
    """视觉规则库：从竞品洞察提炼的可验证假设，带状态机。"""

    __tablename__ = "visual_rules"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), default="")
    layer: Mapped[str] = mapped_column(String(40), default="composition")
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="")
    source_insight_ids: Mapped[list] = mapped_column(JSON, default=list)
    scope: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(40), default="hypothesis")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project: Mapped[Project] = relationship(back_populates="rules")
    applications: Mapped[list["RuleApplication"]] = relationship(back_populates="rule", cascade="all, delete-orphan")
    validations: Mapped[list["RuleValidation"]] = relationship(back_populates="rule", cascade="all, delete-orphan")


class RuleApplication(Base):
    """规则应用记录：记录某张图片规格实际采用了哪些视觉规则。"""

    __tablename__ = "rule_applications"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    rule_id: Mapped[str] = mapped_column(ForeignKey("visual_rules.id"), nullable=False)
    image_spec_id: Mapped[str] = mapped_column(ForeignKey("image_specs.id"), nullable=True)
    applied_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    rule: Mapped[VisualRule] = relationship(back_populates="applications")


class RuleValidation(Base):
    """规则验证记录：把上架后的数据回流到具体规则，判定是否成立。"""

    __tablename__ = "rule_validations"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    rule_id: Mapped[str] = mapped_column(ForeignKey("visual_rules.id"), nullable=False)
    verdict: Mapped[str] = mapped_column(String(40), default="inconclusive")
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    rule: Mapped[VisualRule] = relationship(back_populates="validations")


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    cron: Mapped[str] = mapped_column(String(120), default="0 9 * * 1")
    competitor_ids: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(default=True)
    last_run: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_run: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class StudioDraft(Base):
    """One editable page collection per project, separate from generated briefs."""

    __tablename__ = "studio_drafts"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    pages: Mapped[list] = mapped_column(JSON, nullable=False)


class StudioVersion(Base):
    """Immutable snapshot of a saved set, including stable page keys."""

    __tablename__ = "studio_versions"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    pages: Mapped[list] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class StudioTemplate(Base):
    """Shared layout geometry only. No project copy, images or review state."""

    __tablename__ = "studio_templates"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    layout: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
