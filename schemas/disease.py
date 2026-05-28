"""Disease entity schema — section 7.1 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import ProvenanceInfo, SourceName, utc_now_iso, make_entity_id


class DiseaseEntity(BaseModel):
    entity_type: Literal["disease"] = "disease"
    disease_id: str = Field(default_factory=lambda: make_entity_id("dis"))
    standard_name: str
    aliases: list[str] = Field(default_factory=list)
    source_names: list[SourceName] = Field(default_factory=list)
    summary: str | None = None
    causes: list[str] = Field(default_factory=list)
    symptoms: list[str] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    diagnosis: list[str] = Field(default_factory=list)
    treatments: list[str] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    prevention: list[str] = Field(default_factory=list)
    complications: list[str] = Field(default_factory=list)
    related_diseases: list[str] = Field(default_factory=list)
    risk_groups: list[str] = Field(default_factory=list)
    source_sites: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[ProvenanceInfo]] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        """Return (field_name, zh_label) pairs for CSV export."""
        return [
            ("entity_type", "实体类型"), ("disease_id", "疾病ID"),
            ("standard_name", "标准名称"), ("aliases", "别名"),
            ("summary", "概述"), ("causes", "病因"),
            ("symptoms", "症状"), ("checks", "检查"),
            ("diagnosis", "诊断"), ("treatments", "治疗"),
            ("medications", "用药"), ("departments", "就诊科室"),
            ("prevention", "预防"), ("complications", "并发症"),
            ("related_diseases", "相关疾病"), ("risk_groups", "易感人群"),
            ("source_sites", "来源站点"), ("source_urls", "来源URL"),
            ("updated_at", "更新时间"),
        ]
