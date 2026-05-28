"""Treatment entity schema."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import ProvenanceInfo, utc_now_iso, make_entity_id


class TreatmentEntity(BaseModel):
    entity_type: Literal["treatment"] = "treatment"
    treatment_id: str = Field(default_factory=lambda: make_entity_id("trt"))
    standard_name: str
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    applicable_diseases: list[str] = Field(default_factory=list)
    method: str | None = None
    precautions: list[str] = Field(default_factory=list)
    source_sites: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[ProvenanceInfo]] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("treatment_id", "治疗ID"),
            ("standard_name", "治疗名称"), ("aliases", "别名"),
            ("description", "描述"), ("applicable_diseases", "适用疾病"),
            ("method", "治疗方法"), ("precautions", "注意事项"),
            ("source_sites", "来源站点"), ("source_urls", "来源URL"),
            ("updated_at", "更新时间"),
        ]
