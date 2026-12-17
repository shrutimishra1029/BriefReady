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


class ProjectProfileId(str, Enum):
    AUTO = "auto"
    WEB_APP = "web_app"
    BRANDING = "branding"
    VIDEO = "video"
    COPYWRITING = "copywriting"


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
    CONFLICT = "conflict"


ProvenanceType = Literal["initial_message", "client_reply", "user_edited", "missing"]
SourceOrigin = Literal["initial_message", "client_reply"]
ToneOption = Literal["casual", "formal"]


class ThreadMessageInput(BaseModel):
    sender: str = Field(default="Client", min_length=1, max_length=60)
    timestamp: Optional[str] = Field(default=None, max_length=40)
    text: str = Field(..., min_length=1, max_length=6000)
    source: SourceOrigin = "initial_message"


class ThreadMessage(BaseModel):
    id: str
    index: int
    sender: str
    timestamp: Optional[str] = None
    text: str
    source: SourceOrigin = "initial_message"
    offset_start: int
    offset_end: int

    @property
    def display_label(self) -> str:
        prefix = f"Reply {self.index}" if self.source == "client_reply" else f"Msg {self.index}"
        if self.timestamp:
            return f"{prefix} · {self.sender} ({self.timestamp})"
        return f"{prefix} · {self.sender}"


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
    source: SourceOrigin = "initial_message"
    message_id: Optional[str] = None
    message_label: Optional[str] = None


class ConflictItem(BaseModel):
    id: str
    conflict_type: Literal[
        "scope_count",
        "deadline",
        "budget",
        "scope_vs_features",
        "responsibility",
        "revisions",
    ]
    slot: SlotId
    title: str
    explanation: str
    quote_a: str
    start_a: int
    end_a: int
    message_id_a: Optional[str] = None
    message_label_a: Optional[str] = None
    quote_b: str
    start_b: int
    end_b: int
    message_id_b: Optional[str] = None
    message_label_b: Optional[str] = None
    reconciliation_question: str
    casual_question: Optional[str] = None
    formal_question: Optional[str] = None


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
    conflict_count: int = 0


class BriefField(BaseModel):
    slot: SlotId
    label: str
    value: str
    is_confirmed: bool
    source_item_ids: list[str] = Field(default_factory=list)
    provenance: ProvenanceType = "missing"
    source_quotes: list[str] = Field(default_factory=list)


class ChecklistItem(BaseModel):
    id: str
    text: str
    slot: SlotId
    checked: bool = False
    is_placeholder: bool = False
    source_item_id: Optional[str] = None
    provenance: ProvenanceType = "missing"


class ClientQuestion(BaseModel):
    id: str
    priority: Literal["blocker", "kickoff"]
    slot: SlotId
    question: str
    reason: str
    casual_question: Optional[str] = None
    formal_question: Optional[str] = None
    is_conflict: bool = False


class ReadinessSummary(BaseModel):
    confirmed_count: int
    unclear_count: int
    missing_count: int
    conflict_count: int = 0
    badge: Literal["Not ready to quote", "Needs clarification", "Ready for kickoff"]
    blockers: list[str]
    summary_line: str


class RuleAudit(BaseModel):
    total_proposed: int
    accepted_count: int
    downgraded_by_vague_rule: int
    downgraded_by_value_rule: int
    rejected_by_quote_rule: int
    conflicts_detected: int = 0
    rejected_items: list[RejectedProposal] = Field(default_factory=list)


class BriefFieldDiff(BaseModel):
    slot: SlotId
    label: str
    before_value: str
    after_value: str
    before_provenance: ProvenanceType
    after_provenance: ProvenanceType
    change_type: Literal[
        "resolved",
        "updated",
        "unchanged",
        "new_conflict",
        "preserved_user_edit",
    ]
    reply_quotes: list[str] = Field(default_factory=list)


class ReplyDiffSummary(BaseModel):
    before_badge: str
    after_badge: str
    confirmed_delta: int
    unclear_delta: int
    missing_delta: int
    conflict_delta: int
    closed_blockers: list[str] = Field(default_factory=list)
    remaining_blockers: list[str] = Field(default_factory=list)
    newly_added_items: list[str] = Field(default_factory=list)
    field_diffs: list[BriefFieldDiff] = Field(default_factory=list)


class ReviewRequest(BaseModel):
    message: str = Field(default="", max_length=12000)
    messages: Optional[list[ThreadMessageInput]] = None
    profile: ProjectProfileId = ProjectProfileId.AUTO
    force_offline: bool = False


class ReplyRequest(BaseModel):
    original_text: str = Field(default="", max_length=12000)
    messages: Optional[list[ThreadMessageInput]] = None
    reply_text: str = Field(..., min_length=1, max_length=6000)
    reply_sender: str = Field(default="Client Reply", min_length=1, max_length=60)
    reply_timestamp: Optional[str] = Field(default=None, max_length=40)
    profile: ProjectProfileId = ProjectProfileId.AUTO
    force_offline: bool = False
    user_edited_fields: dict[str, str] = Field(default_factory=dict)


class ReviewResponse(BaseModel):
    original_text: str
    mode: Literal["ai_verified", "limited_offline"]
    mode_notice: str
    provider_used: Optional[str] = None
    profile_used: ProjectProfileId = ProjectProfileId.AUTO
    profile_label: str = "General (Auto)"
    suggested_profile: Optional[ProjectProfileId] = None
    messages: list[ThreadMessage] = Field(default_factory=list)
    conflicts: list[ConflictItem] = Field(default_factory=list)
    readiness: ReadinessSummary
    slots: list[SlotReview]
    items: list[ValidatedItem]
    brief_fields: list[BriefField]
    checklist: list[ChecklistItem]
    questions: list[ClientQuestion]
    audit: RuleAudit
    reply_diff: Optional[ReplyDiffSummary] = None


class ProfileInfo(BaseModel):
    id: ProjectProfileId
    label: str
    short_label: str
    description: str
    extra_checks: list[str]


class SampleMessage(BaseModel):
    id: str
    title: str
    tag: str
    message: str
    profile: ProjectProfileId = ProjectProfileId.AUTO
    is_thread: bool = False
    sample_reply: Optional[str] = None


class ExportPdfRequest(BaseModel):
    project_title: str = Field(default="Verified Project Brief", max_length=140)
    profile_label: str = Field(default="General (Auto)", max_length=60)
    tone: ToneOption = "formal"
    original_text: str = Field(..., min_length=1, max_length=18000)
    messages: list[ThreadMessage] = Field(default_factory=list)
    readiness: ReadinessSummary
    brief_fields: list[BriefField]
    checklist: list[ChecklistItem]
    questions: list[ClientQuestion] = Field(default_factory=list)
    conflicts: list[ConflictItem] = Field(default_factory=list)
    items: list[ValidatedItem] = Field(default_factory=list)


class BenchmarkCaseResult(BaseModel):
    id: str
    number: int
    category: Literal["core_rules", "conflicts", "reply_loop", "profiles"]
    title: str
    passed: bool
    summary: str
    expected_check: str
    duration_ms: float


class BenchmarkResponse(BaseModel):
    total: int
    passed: int
    failed: int
    pass_rate: float
    zero_unquoted_invariant: bool
    total_duration_ms: float
    cases: list[BenchmarkCaseResult]
