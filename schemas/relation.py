"""Relation entity schema — section 7.7 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import utc_now_iso


class RelationEntity(BaseModel):
    entity_type: Literal["relation"] = "relation"
    subject: str
    predicate: str  # e.g., "disease_has_symptom"
    object: str
    source_site: str = ""
    source_url: str = ""
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    extracted_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("subject", "主体"),
            ("predicate", "关系"), ("object", "客体"),
            ("source_site", "来源站点"), ("source_url", "来源URL"),
            ("confidence", "置信度"), ("extracted_at", "抽取时间"),
        ]
