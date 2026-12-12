from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


Case = Annotated[str, Field(pattern=r"^case_[0-9]+$")]
Campaign = Annotated[str, Field(pattern=r"^campaign_[0-9]+$")]
Ad = Annotated[str, Field(pattern=r"^ad_[0-9]+$")]
Scope = Annotated[str, Field(pattern=r"^scope_[0-9]+$")]
Delivery = Annotated[str, Field(pattern=r"^delivery_[0-9]+$")]
Money = Annotated[Decimal, Field(ge=0)]


class ClientConstraints(Record):
    budget_usd: Money
    objective: Literal["cost_per_outcome", "net_value", "max_confirmed_outcomes"]
    success_event: str
    outcome_value_usd: Decimal | None
    incentive_cost_usd: Money | None
    secondary_metric: str
    secondary_operator: Literal["<=", ">="]
    secondary_limit_pct: Decimal = Field(ge=0, le=100)


class MarketingRequest(ClientConstraints):
    case_id: Case
    campaign_id: Campaign
    question: str = Field(min_length=1)
    as_of: date
    decision_deadline: date

    @model_validator(mode="after")
    def valid_dates(self):
        if self.as_of > self.decision_deadline:
            raise ValueError("deadline before as_of")
        return self

    def interpretation_input(self):
        return self.model_dump(mode="json")


class WorkedPlan(Record):
    case_id: Case
    allocations_json: list[dict]
    unallocated_budget_usd: Money
    decision_metrics_json: list[dict]
    creative_recommendations_json: list[dict]
    comparisons_json: list[dict]
    evidence_refs_json: list[dict]
    rationale: str


class CampaignBrief(Record):
    campaign_id: Campaign
    path: str
    text: str


class Advertisement(Record):
    ad_id: Ad
    campaign_id: Campaign
    ad_copy: str | None
    cta: str | None
    media_path: str
    ad_source: Literal["campaign", "peer"]
    brand: str


class CreativeVariant(Advertisement):
    @property
    def ad_variant_id(self):
        return self.ad_id


class Market(Record):
    scope_id: Scope
    case_id: Case | None
    country: str
    region: str | None
    audience: str
    platform: str
    channel: str
    device: str | None
    os: str | None
    language: str | None
    age_band: str | None
    eligible: Literal[0, 1] | None
    max_spend_usd: Money | None


class AdLimit(Record):
    limit_id: str = Field(pattern=r"^ad-limit_\d+$")
    scope_id: Scope
    ad_id: Ad
    max_spend_usd: Money | None
    remaining_capacity: int | None
    effective_on: date
    reported_on: date
    reason: str


class DeliveryRecord(Record):
    delivery_id: Delivery
    scope_id: Scope
    delivery_date: date
    impressions: int
    clicks: int
    interactions: int | None
    video_starts: int | None
    spend_usd: Money
    ad_id: Ad


class Published(Record):
    delivery_id: Delivery
    reported_on: date


class OutcomeReport(Published):
    report_id: str = Field(pattern=r"^outcome-report_\d+$")
    event: str
    stage: Literal["outcome", "funnel"]
    count: int | None
    settles_on: date | None
    measurement_definition: str | None


class SecondaryMetricReport(Published):
    report_id: str = Field(pattern=r"^secondary-report_\d+$")
    metric: str
    numerator: int | None
    denominator: int | None
    window_days: int
    settles_on: date | None


class ABComparison(Published):
    comparison_id: str = Field(pattern=r"^ab-test_\d+$")
    arm_id: str = Field(pattern=r"^arm_\d+$")
    assignment_method: str
    changed_element: str
    held_fixed: str


class Segment(Published):
    segment_report_id: str = Field(pattern=r"^video-segment_\d+$")
    segment_start_ms: int
    segment_end_ms: int
    playbacks_at_start: int
    playbacks_at_end: int
    cta_clicks: int | None


class MediaAsset(Record):
    path: str
    mime: str
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    error: str | None = None


class EvidenceReference(Record):
    source_database: str
    source_table: str | None
    source_id: str
    campaign_id: Campaign
    case_id: Case | None = None
    ad_id: Ad | None = None
    scope_id: Scope | None = None
    delivery_id: Delivery | None = None
    delivery_date: date | None = None
    reported_on: date | None = None


class Evidence(Record):
    record: SerializeAsAny[Record]
    reference: EvidenceReference
