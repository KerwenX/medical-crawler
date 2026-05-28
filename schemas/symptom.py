"""Symptom entity schema — section 7.2 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import ProvenanceInfo, utc_now_iso, make_entity_id


class SymptomEntity(BaseModel):
    entity_type: Literal["symptom"] = "symptom"
    symptom_id: str = Field(default_factory=lambda: make_entity_id("sym"))
    standard_name: str
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    possible_diseases: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    related_symptoms: list[str] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    source_sites: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[ProvenanceInfo]] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("symptom_id", "症状ID"),
            ("standard_name", "标准名称"), ("aliases", "别名"),
            ("description", "症状描述"), ("possible_diseases", "可能疾病"),
            ("departments", "相关科室"), ("related_symptoms", "伴随症状"),
            ("checks", "检查建议"), ("source_sites", "来源站点"),
            ("source_urls", "来源URL"), ("updated_at", "更新时间"),
        ]
