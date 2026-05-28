"""Shared types and enums used across all schemas and core modules."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────────


class PageTypeEnum(str, Enum):
    INDEX = "INDEX"
    LIST = "LIST"
    PAGINATION = "PAGINATION"
    DISEASE_DETAIL = "DISEASE_DETAIL"
    SYMPTOM_DETAIL = "SYMPTOM_DETAIL"
    DRUG_DETAIL = "DRUG_DETAIL"
    CHECK_DETAIL = "CHECK_DETAIL"
    TREATMENT_DETAIL = "TREATMENT_DETAIL"
    DOCTOR_DETAIL = "DOCTOR_DETAIL"
    PUBLIC_QA_DETAIL = "PUBLIC_QA_DETAIL"
    RELATED_ENTITY = "RELATED_ENTITY"
    TAG = "TAG"
    SEARCH = "SEARCH"
    INVALID = "INVALID"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"


PageType = PageTypeEnum  # alias for backward compatibility

# Priority mapping per requirements doc section 6.1
PAGE_TYPE_PRIORITY: dict[PageTypeEnum, int] = {
    PageTypeEnum.DISEASE_DETAIL: 0,
    PageTypeEnum.SYMPTOM_DETAIL: 0,
    PageTypeEnum.DRUG_DETAIL: 0,
    PageTypeEnum.CHECK_DETAIL: 0,
    PageTypeEnum.TREATMENT_DETAIL: 0,
    PageTypeEnum.PUBLIC_QA_DETAIL: 1,
    PageTypeEnum.DOCTOR_DETAIL: 1,
    PageTypeEnum.INDEX: 1,
    PageTypeEnum.LIST: 1,
    PageTypeEnum.PAGINATION: 2,
    PageTypeEnum.RELATED_ENTITY: 2,
    PageTypeEnum.TAG: 3,
    PageTypeEnum.SEARCH: 4,
    PageTypeEnum.INVALID: 9,
    PageTypeEnum.BLOCKED: 9,
    PageTypeEnum.UNKNOWN: 9,
}

# URL blacklist patterns (default, overridable per site)
DEFAULT_DENY_PATTERNS = [
    "/login", "/register", "/signin", "/signup",
    "/user", "/account", "/comment", "/review",
    "/share", "/report", "/ad", "/ads",
    "/pay", "/order", "/cart", "/download",
]

# Tracking params to strip during canonicalization
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term",
                   "utm_content", "spm", "from", "ref", "source", "track"}

# UTM-like params from query string
TRACKING_QS_KEYS = set(TRACKING_PARAMS)


# ── Shared Data Models ─────────────────────────────────────────────────────


class SourceName(BaseModel):
    """One name-source pairing for an entity."""
    name: str
    source_site: str
    source_url: str


class ProvenanceInfo(BaseModel):
    """Per-field provenance tracking."""
    source_site: str
    source_url: str
    extracted_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class TextPair(BaseModel):
    """raw_text + clean_text pair for long text fields."""
    raw_text: str
    clean_text: str


class CsvFieldSpec(BaseModel):
    """Mapping from entity field to CSV column."""
    field: str
    label_zh: str
    label_en: str = ""


# ── Pipeline Data Models ──────────────────────────────────────────────────


class UrlItem(BaseModel):
    """An item in the URL discovery queue."""
    url: str
    canonical_url: str = ""
    page_type: PageTypeEnum = PageTypeEnum.UNKNOWN
    priority: int = 9
    depth: int = 0
    parent_url: str = ""
    added_at: float = Field(
        default_factory=lambda: datetime.now(timezone.utc).timestamp()
    )

    def __lt__(self, other: UrlItem) -> bool:
        return (self.priority, self.added_at) < (other.priority, other.added_at)


class UrlProgress(BaseModel):
    """Per-URL tracking for checkpoint/resume."""
    url: str
    canonical_url: str
    status: str = "discovered"  # discovered | fetched | parsed | failed | skipped
    page_type: PageTypeEnum = PageTypeEnum.UNKNOWN
    retry_count: int = 0
    last_error: str = ""
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class RunState(BaseModel):
    """Run-level statistics for checkpoint and reporting."""
    run_id: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    )
    site_name: str
    status: str = "running"  # running | paused | completed | failed
    started_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    last_checkpoint_at: str = ""
    urls_discovered: int = 0
    urls_fetched: int = 0
    urls_parsed: int = 0
    urls_failed: int = 0
    urls_skipped: int = 0
    entities_extracted: dict[str, int] = Field(default_factory=dict)
    timed_out: int = 0
    blocked: int = 0


class FetchResult(BaseModel):
    """Result of a single page fetch."""
    url: str
    final_url: str = ""
    title: str = ""
    html: str = ""
    status_code: int = 0
    headers: dict[str, str] = Field(default_factory=dict)
    error: str = ""
    fetch_time_ms: float = 0.0
    content_length: int = 0


class FetchedPage(BaseModel):
    """Parsed representation after fetch + page type detection."""
    url: str
    final_url: str
    title: str
    html: str
    status_code: int
    detected_page_type: PageTypeEnum = PageTypeEnum.UNKNOWN
    breadcrumb: list[str] = Field(default_factory=list)
    meta: dict[str, str] = Field(default_factory=dict)
    jsonld: dict[str, Any] = Field(default_factory=dict)
    h1_texts: list[str] = Field(default_factory=list)
    fetch_time_ms: float = 0.0


class ParseResult(BaseModel):
    """Result of parsing a page into structured entities."""
    entity_type: str
    entity_data: dict[str, Any] = Field(default_factory=dict)
    relations: list[dict[str, Any]] = Field(default_factory=list)
    additional_entities: list[dict[str, Any]] = Field(default_factory=list)
    extracted_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    confidence: float = 1.0
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


# ── Helpers ────────────────────────────────────────────────────────────────


def make_entity_id(prefix: str) -> str:
    """Generate a unique entity ID with a type prefix."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Relation predicate constants ───────────────────────────────────────────

RELATION_PREDICATES: dict[str, str] = {
    "disease_has_symptom": "疾病有症状",
    "disease_has_cause": "疾病有病因",
    "disease_has_check": "疾病需检查",
    "disease_has_treatment": "疾病有治疗",
    "disease_has_medication": "疾病需用药",
    "disease_belongs_to_department": "疾病归属科室",
    "disease_has_complication": "疾病有并发症",
    "disease_has_prevention": "疾病可预防",
    "disease_related_to_disease": "疾病相关疾病",
    "symptom_may_indicate_disease": "症状可能疾病",
    "symptom_belongs_to_department": "症状归属科室",
    "check_applies_to_disease": "检查适用疾病",
    "check_applies_to_symptom": "检查适用症状",
    "drug_treats_disease": "药品治疗疾病",
    "drug_has_contraindication": "药品有禁忌",
    "doctor_specializes_in_disease": "医生擅长疾病",
    "doctor_belongs_to_department": "医生归属科室",
    "qa_mentions_disease": "问诊提及疾病",
    "qa_mentions_symptom": "问诊提及症状",
    "qa_mentions_drug": "问诊提及药品",
}
