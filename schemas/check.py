"""Check/Examination entity schema — section 7.4 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import ProvenanceInfo, utc_now_iso, make_entity_id


class CheckEntity(BaseModel):
    entity_type: Literal["check"] = "check"
    check_id: str = Field(default_factory=lambda: make_entity_id("chk"))
    standard_name: str
    aliases: list[str] = Field(default_factory=list)
    purpose: str | None = None
    applicable_diseases: list[str] = Field(default_factory=list)
    applicable_symptoms: list[str] = Field(default_factory=list)
    preparation: str | None = None
    procedure: str | None = None
    result_interpretation: str | None = None
    precautions: list[str] = Field(default_factory=list)
    source_sites: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[ProvenanceInfo]] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("check_id", "检查ID"),
            ("standard_name", "检查名称"), ("aliases", "别名"),
            ("purpose", "检查目的"), ("applicable_diseases", "适用疾病"),
            ("applicable_symptoms", "适用症状"), ("preparation", "检查前准备"),
            ("procedure", "检查过程"), ("result_interpretation", "指标解释"),
            ("precautions", "注意事项"), ("source_sites", "来源站点"),
            ("source_urls", "来源URL"), ("updated_at", "更新时间"),
        ]
