from __future__ import annotations

from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class SlotId(str, Enum):
    PROJECT_GOAL = "project_goal"
    DELIVERABLES_SCOPE = "deliverables_scope"
    FEATURES_SPECS = "features_specs"
    DATES_DEADLINES = "dates_deadlines"
    RESPONSIBILITIES = "responsibilities"
    CONSTRAINTS_BUDGET = "constraints_budget"
    DEFINITION_OF_DONE = "definition_of_done"


SLOT_METADATA: dict[SlotId, dict[str, str]] = {
    SlotId.PROJECT_GOAL: {
        "order": "1",
        "title": "Project goal and type",
        "brief_label": "Project Goal & Type",
        "hint": "Clear output (e.g. 5-page portfolio site, 30-second promo video)",
    },
    SlotId.DELIVERABLES_SCOPE: {
        "order": "2",
        "title": "Deliverables and scope",
        "brief_label": "Deliverables & Scope",
        "hint": "Concrete count or list (e.g. 3 logo concepts, 5 pages, 4 screens)",
    },
    SlotId.FEATURES_SPECS: {
        "order": "3",
        "title": "Features and specifications",
        "brief_label": "Features & Specifications",
        "hint": "Specific functions or formats (e.g. contact form, SVG + PNG, 1080p)",
    },
    SlotId.DATES_DEADLINES: {
        "order": "4",
        "title": "Dates and deadlines",
        "brief_label": "Dates & Deadlines",
        "hint": "Concrete date, duration, or milestone (e.g. by 20 January, in 2 weeks)",
    },
    SlotId.RESPONSIBILITIES: {
        "order": "5",
        "title": "Responsibilities",
        "brief_label": "Responsibilities",
        "hint": "Who supplies text, images, brand files, and hosting",
    },
    SlotId.CONSTRAINTS_BUDGET: {
        "order": "6",
        "title": "Constraints and budget",
        "brief_label": "Constraints & Budget",
        "hint": "Concrete budget figure, platform, brand rule, or technical must-have",
    },
    SlotId.DEFINITION_OF_DONE: {
        "order": "7",
        "title": "Definition of done",
        "brief_label": "Definition of Done",
        "hint": "Acceptance rules, number of revisions, and final handover format",
    },
}

SLOT_ORDER: list[SlotId] = [
    SlotId.PROJECT_GOAL,
    SlotId.DELIVERABLES_SCOPE,
    SlotId.FEATURES_SPECS,
    SlotId.DATES_DEADLINES,
    SlotId.RESPONSIBILITIES,
    SlotId.CONSTRAINTS_BUDGET,
    SlotId.DEFINITION_OF_DONE,
]


class ItemStatus(str, Enum):
    CONFIRMED = "confirmed"
    UNCLEAR = "unclear"
    MISSING = "missing"


class RawProposedItem(BaseModel):
    """Strict schema that the LLM (or offline extractor) proposes before code validation."""
    model_config = ConfigDict(extra="ignore")

    slot: SlotId
    status: Literal["confirmed", "unclear"]
    summary: str = Field(..., min_length=1, max_length=240)
    quote: str = Field(..., min_length=1, max_length=320)
    category: Optional[str] = Field(
        default=None,
        description="Optional sub-tag such as 'budget', 'style', 'date', 'revisions', 'content'",
    )


class ValidatedItem(BaseModel):
    id: str
    slot: SlotId
    status: ItemStatus
    summary: str
    quote: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    match_type: Optional[Literal["exact", "fuzzy"]] = None
    rule_notes: list[str] = Field(default_factory=list)
    vague_terms_found: list[str] = Field(default_factory=list)
    parsed_value: Optional[str] = None
    is_blocker: bool = False


class RejectedProposal(BaseModel):
    slot: SlotId
    proposed_status: str
    summary: str
    proposed_quote: str
    reason: str


class SlotReview(BaseModel):
    slot: SlotId
    order: int
    title: str
    hint: str
    items: list[ValidatedItem]
    confirmed_count: int
    unclear_count: int
    missing_count: int


class BriefField(BaseModel):
    slot: SlotId
    label: str
    value: str
    is_confirmed: bool
    source_item_ids: list[str] = Field(default_factory=list)


class ChecklistItem(BaseModel):
    id: str
    text: str
    slot: SlotId
    checked: bool = False
    is_placeholder: bool = False
    source_item_id: Optional[str] = None


class ClientQuestion(BaseModel):
    id: str
    priority: Literal["blocker", "kickoff"]
    slot: SlotId
    question: str
    reason: str


class ReadinessSummary(BaseModel):
    confirmed_count: int
    unclear_count: int
    missing_count: int
    badge: Literal["Not ready to quote", "Needs clarification", "Ready for kickoff"]
    blockers: list[str]
    summary_line: str


class RuleAudit(BaseModel):
    total_proposed: int
    accepted_count: int
    downgraded_by_vague_rule: int
    downgraded_by_value_rule: int
    rejected_by_quote_rule: int
    rejected_items: list[RejectedProposal] = Field(default_factory=list)


class ReviewRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=12000)
    force_offline: bool = False


class ReviewResponse(BaseModel):
    original_text: str
    mode: Literal["ai_verified", "limited_offline"]
    mode_notice: str
    provider_used: Optional[str] = None
    readiness: ReadinessSummary
    slots: list[SlotReview]
    items: list[ValidatedItem]
    brief_fields: list[BriefField]
    checklist: list[ChecklistItem]
    questions: list[ClientQuestion]
    audit: RuleAudit


class SampleMessage(BaseModel):
    id: str
    title: str
    tag: str
    message: str
