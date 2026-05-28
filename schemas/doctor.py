"""Doctor public profile entity — section 7.5 of requirements."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Literal

from schemas.common import utc_now_iso, make_entity_id


class DoctorEntity(BaseModel):
    entity_type: Literal["doctor"] = "doctor"
    doctor_id: str = Field(default_factory=lambda: make_entity_id("doc"))
    name: str
    hospital: str | None = None
    department: str | None = None
    title: str | None = None
    specialties: list[str] = Field(default_factory=list)
    public_profile: str | None = None
    source_site: str = ""
    source_url: str = ""
    updated_at: str = Field(default_factory=utc_now_iso)

    @classmethod
    def csv_fields(cls) -> list[tuple[str, str]]:
        return [
            ("entity_type", "实体类型"), ("doctor_id", "医生ID"),
            ("name", "姓名"), ("hospital", "医院"),
            ("department", "科室"), ("title", "职称"),
            ("specialties", "擅长方向"), ("public_profile", "公开简介"),
            ("source_site", "来源站点"), ("source_url", "来源URL"),
            ("updated_at", "更新时间"),
        ]
