"""Tests for Pydantic schemas — validation, defaults, and serialization."""

import json
import pytest
from datetime import datetime

from schemas.disease import DiseaseEntity
from schemas.symptom import SymptomEntity
from schemas.drug import DrugEntity
from schemas.check import CheckEntity
from schemas.treatment import TreatmentEntity
from schemas.doctor import DoctorEntity
from schemas.public_qa_knowledge import PublicQaKnowledgeEntity
from schemas.relation import RelationEntity
from schemas.common import (
    PageTypeEnum, ProvenanceInfo, TextPair, SourceName, UrlItem,
    RunState, FetchResult, FetchedPage, ParseResult,
    make_entity_id, utc_now_iso, PAGE_TYPE_PRIORITY,
)


class TestDiseaseEntity:
    def test_minimal_creation(self):
        e = DiseaseEntity(standard_name="高血压")
        assert e.entity_type == "disease"
        assert e.disease_id.startswith("dis_")
        assert e.standard_name == "高血压"
        assert e.source_urls == []

    def test_full_creation(self):
        e = DiseaseEntity(
            standard_name="糖尿病",
            aliases=["消渴症"],
            summary="糖尿病是一种代谢性疾病",
            departments=["内分泌科"],
            source_sites=["haodf"],
            source_urls=["https://haodf.com/jibing-tangniaobing.html"],
        )
        assert "消渴症" in e.aliases
        assert len(e.source_urls) == 1
        assert e.updated_at

    def test_model_dump(self):
        e = DiseaseEntity(standard_name="感冒", causes=["病毒感染"])
        d = e.model_dump()
        assert d["entity_type"] == "disease"
        assert d["standard_name"] == "感冒"

    def test_field_provenance(self):
        prov = ProvenanceInfo(source_site="haodf", source_url="http://x", confidence=0.9)
        e = DiseaseEntity(
            standard_name="test",
            field_provenance={"summary": [prov]},
        )
        assert len(e.field_provenance["summary"]) == 1
        assert e.field_provenance["summary"][0].confidence == 0.9

    def test_json_serialization(self):
        e = DiseaseEntity(standard_name="肺炎")
        s = e.model_dump_json()
        data = json.loads(s)
        assert data["entity_type"] == "disease"
        assert data["standard_name"] == "肺炎"

    def test_csv_fields(self):
        fields = DiseaseEntity.csv_fields()
        assert len(fields) >= 10
        assert (fields[0][0], fields[0][1]) == ("entity_type", "实体类型")


class TestSymptomEntity:
    def test_creation(self):
        e = SymptomEntity(standard_name="头痛", description="头部疼痛的症状")
        assert e.entity_type == "symptom"
        assert e.symptom_id.startswith("sym_")

    def test_possible_diseases(self):
        e = SymptomEntity(standard_name="咳嗽", possible_diseases=["感冒", "肺炎", "支气管炎"])
        assert len(e.possible_diseases) == 3


class TestDrugEntity:
    def test_creation(self):
        e = DrugEntity(standard_name="阿莫西林", generic_name="阿莫西林胶囊")
        assert e.entity_type == "drug"

    def test_brand_names(self):
        e = DrugEntity(standard_name="布洛芬", brand_names=["芬必得", "美林"])
        assert len(e.brand_names) == 2


class TestCheckEntity:
    def test_creation(self):
        e = CheckEntity(standard_name="血常规", purpose="评估血液基本状况")
        assert e.entity_type == "check"

    def test_applicable_diseases(self):
        e = CheckEntity(standard_name="心电图", applicable_diseases=["心脏病", "心律失常"])
        assert len(e.applicable_diseases) == 2


class TestTreatmentEntity:
    def test_creation(self):
        e = TreatmentEntity(standard_name="青霉素治疗", applicable_diseases=["肺炎"])
        assert e.entity_type == "treatment"


class TestDoctorEntity:
    def test_creation(self):
        e = DoctorEntity(
            name="张医生", hospital="北京协和医院",
            department="内分泌科", title="主任医师",
        )
        assert e.entity_type == "doctor"
        assert e.name == "张医生"

    def test_specialties_list(self):
        e = DoctorEntity(name="李医生", specialties=["糖尿病", "甲状腺疾病"])
        assert "糖尿病" in e.specialties


class TestPublicQaKnowledgeEntity:
    def test_minimal_creation(self):
        e = PublicQaKnowledgeEntity(question_title="感冒了怎么办")
        assert e.entity_type == "public_qa_knowledge"
        assert e.privacy_filtered is False

    def test_with_privacy_removal(self):
        e = PublicQaKnowledgeEntity(
            question_title="test",
            privacy_filtered=True,
            removed_sensitive_fields=["phone", "address"],
        )
        assert e.privacy_filtered
        assert "phone" in e.removed_sensitive_fields


class TestRelationEntity:
    def test_creation(self):
        r = RelationEntity(
            subject="高血压", predicate="disease_has_symptom",
            object="头痛", source_site="haodf",
            source_url="http://x", confidence=0.95,
        )
        assert r.entity_type == "relation"
        assert r.predicate == "disease_has_symptom"

    def test_confidence_range(self):
        with pytest.raises(Exception):
            RelationEntity(subject="A", predicate="has_X", object="B", confidence=1.5)


class TestCommonModels:
    def test_make_entity_id(self):
        eid = make_entity_id("dis")
        assert eid.startswith("dis_")
        assert len(eid) > 4
        # uniqueness
        ids = {make_entity_id("test") for _ in range(100)}
        assert len(ids) == 100

    def test_utc_now_iso(self):
        t = utc_now_iso()
        assert "T" in t
        assert "+" in t or "Z" in t

    def test_url_item_priority_ordering(self):
        u1 = UrlItem(url="http://a/detail", page_type=PageTypeEnum.DISEASE_DETAIL, priority=0)
        u2 = UrlItem(url="http://b/list", page_type=PageTypeEnum.LIST, priority=1)
        assert u1 < u2

    def test_url_item_same_priority_tiebreak_by_time(self):
        u1 = UrlItem(url="http://a", priority=0, added_at=100.0)
        u2 = UrlItem(url="http://b", priority=0, added_at=200.0)
        assert u1 < u2

    def test_page_type_priority_values(self):
        assert PAGE_TYPE_PRIORITY[PageTypeEnum.DISEASE_DETAIL] == 0
        assert PAGE_TYPE_PRIORITY[PageTypeEnum.PUBLIC_QA_DETAIL] == 1
        assert PAGE_TYPE_PRIORITY[PageTypeEnum.SEARCH] == 4
        assert PAGE_TYPE_PRIORITY[PageTypeEnum.INVALID] == 9

    def test_run_state_defaults(self):
        rs = RunState(site_name="test")
        assert rs.status == "running"
        assert rs.run_id
        assert rs.urls_discovered == 0

    def test_fetched_page_detected_type_default(self):
        fp = FetchedPage(url="http://a", final_url="http://a", title="T", html="<html>", status_code=200)
        assert fp.detected_page_type == PageTypeEnum.UNKNOWN

    def test_parse_result_warnings(self):
        pr = ParseResult(entity_type="disease", warnings=["field X empty"])
        assert pr.warnings == ["field X empty"]

    def test_provenance_info_default_confidence(self):
        pi = ProvenanceInfo(source_site="s", source_url="u")
        assert pi.confidence == 1.0

    def test_source_name_model(self):
        sn = SourceName(name="糖尿病", source_site="haodf", source_url="http://x")
        d = sn.model_dump()
        assert d["name"] == "糖尿病"

    def test_text_pair_model(self):
        tp = TextPair(raw_text="<p>Hello</p>", clean_text="Hello")
        assert tp.raw_text == "<p>Hello</p>"
        assert tp.clean_text == "Hello"

    def test_fetch_result_error_tracking(self):
        fr = FetchResult(url="http://x", error="Timeout", status_code=0)
        assert fr.error == "Timeout"
        assert fr.html == ""
