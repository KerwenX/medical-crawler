"""Drug entity schema — section 7.3 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import ProvenanceInfo, utc_now_iso, make_entity_id


class DrugEntity(BaseModel):
    entity_type: Literal["drug"] = "drug"
    drug_id: str = Field(default_factory=lambda: make_entity_id("drg"))
    standard_name: str
    generic_name: str | None = None
    brand_names: list[str] = Field(default_factory=list)
    indications: list[str] = Field(default_factory=list)
    dosage: str | None = None
    contraindications: list[str] = Field(default_factory=list)
    adverse_reactions: list[str] = Field(default_factory=list)
    precautions: list[str] = Field(default_factory=list)
    interactions: list[str] = Field(default_factory=list)
    related_diseases: list[str] = Field(default_factory=list)
    source_sites: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[ProvenanceInfo]] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("drug_id", "药品ID"),
            ("standard_name", "药品名称"), ("generic_name", "通用名"),
            ("brand_names", "商品名"), ("indications", "适应症"),
            ("dosage", "用法用量"), ("contraindications", "禁忌"),
            ("adverse_reactions", "不良反应"), ("precautions", "注意事项"),
            ("interactions", "药物相互作用"), ("related_diseases", "相关疾病"),
            ("source_sites", "来源站点"), ("source_urls", "来源URL"),
            ("updated_at", "更新时间"),
        ]
