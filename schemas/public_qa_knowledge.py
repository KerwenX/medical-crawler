"""Public QA Knowledge entity — section 7.6 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import ProvenanceInfo, utc_now_iso, make_entity_id


class PublicQaKnowledgeEntity(BaseModel):
    entity_type: Literal["public_qa_knowledge"] = "public_qa_knowledge"
    qa_id: str = Field(default_factory=lambda: make_entity_id("qa"))
    question_title: str | None = None
    question_topic: str | None = None
    desensitized_question: str | None = None
    generalized_patient_group: str | None = None
    related_diseases: list[str] = Field(default_factory=list)
    related_symptoms: list[str] = Field(default_factory=list)
    related_drugs: list[str] = Field(default_factory=list)
    related_checks: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    medical_advice: list[str] = Field(default_factory=list)
    medication_advice: list[str] = Field(default_factory=list)
    check_advice: list[str] = Field(default_factory=list)
    offline_visit_advice: str | None = None
    risk_warnings: list[str] = Field(default_factory=list)
    privacy_filtered: bool = False
    removed_sensitive_fields: list[str] = Field(default_factory=list)
    source_site: str = ""
    source_url: str = ""
    field_provenance: dict[str, list[ProvenanceInfo]] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("qa_id", "QA ID"),
            ("question_title", "问题标题"), ("question_topic", "问题主题"),
            ("desensitized_question", "脱敏后问题"),
            ("generalized_patient_group", "泛化人群"),
            ("related_diseases", "相关疾病"), ("related_symptoms", "相关症状"),
            ("related_drugs", "相关药品"), ("related_checks", "相关检查"),
            ("departments", "科室建议"), ("medical_advice", "医学建议"),
            ("medication_advice", "用药建议"), ("check_advice", "检查建议"),
            ("offline_visit_advice", "线下就医建议"),
            ("risk_warnings", "风险提示"),
            ("privacy_filtered", "已脱敏"), ("source_site", "来源站点"),
            ("source_url", "来源URL"), ("updated_at", "更新时间"),
        ]
