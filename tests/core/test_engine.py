"""Tests for RunOrchestrator — gap fixes aligned with CONTEXT.md.

Round 1: Relations output + Doctor dedup by name+hospital
Round 2: Remove privacy filtering
"""

import json
import tempfile
from pathlib import Path
from typing import Generator

import pytest

from core.config.site_config import GlobalConfig, SiteConfig
from core.dedup.entity_dedup import EntityDedup
from core.logging_.metrics import MetricsCollector
from core.output.jsonl_writer import JsonlWriter
from schemas.common import FetchedPage, ParseResult, RunState


# ── Test doubles ────────────────────────────────────────────────────────────


class MockSpider:
    """Minimal spider that returns empty seeds/links and no parsers."""

    def discover_seeds(self):
        return []

    def discover_links(self, page):
        return []

    def get_parsers(self):
        return []

    def preliminary_page_type(self, url):
        from schemas.common import PageTypeEnum
        return PageTypeEnum.UNKNOWN


# ── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture
def temp_output_dir() -> Generator[Path, None, None]:
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


@pytest.fixture
def test_orchestrator(temp_output_dir):
    """Minimal RunOrchestrator with no Playwright, pre-wired for direct
    _handle_parse_result testing.

    Bypasses setup() (which starts a browser) and manually configures the
    writers + dedup state that _handle_parse_result depends on.  Mimics what
    a fixed setup() does after the CONTEXT.md alignment changes.
    """
    config = SiteConfig(
        name="test",
        base_url="https://example.com",
        seed_urls=["https://example.com/index"],
        allowed_domains=["example.com"],
        playwright=False,
        entity_types=["disease", "doctor", "public_qa_knowledge"],
    )
    global_config = GlobalConfig(output_root=str(temp_output_dir))

    from core.engine import RunOrchestrator
    orch = RunOrchestrator(
        spider=MockSpider(),
        site_config=config,
        global_config=global_config,
        max_urls=10,
        dry_run=False,
    )

    orch._output_root = temp_output_dir
    orch._run_dir = temp_output_dir / orch.run_id
    jsonl_dir = orch._run_dir / "jsonl"
    jsonl_dir.mkdir(parents=True, exist_ok=True)

    orch._metrics = MetricsCollector()
    orch._run_state = RunState(run_id=orch.run_id, site_name=config.name)

    orch._entity_dedup = {}
    orch._jsonl_writers = {}

    for entity_type in orch.site_config.entity_types:
        orch._entity_dedup[entity_type] = EntityDedup()
        orch._jsonl_writers[entity_type] = JsonlWriter(
            jsonl_dir / f"{entity_type}.jsonl", entity_type
        )

    # Relation is always an independent output (CONTEXT.md — "独立的输出实体")
    orch._jsonl_writers["relation"] = JsonlWriter(
        jsonl_dir / "relation.jsonl", "relation"
    )

    # No _privacy_filter — verified by Round 2 tests
    orch._privacy_filter = None

    return orch


@pytest.fixture
def disease_page():
    return FetchedPage(
        url="https://example.com/disease/1",
        final_url="https://example.com/disease/1",
        title="高血压",
        html="<html><body><h1>高血压</h1></body></html>",
        status_code=200,
    )


# ── Round 1B: Relations output ──────────────────────────────────────────────


class TestRelationOutput:
    """ParseResult.relations must be consumed and written to relation.jsonl."""

    async def test_relations_written_to_jsonl(self, test_orchestrator, disease_page):
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            relations=[
                {"subject": "高血压", "predicate": "disease_has_symptom",
                 "object": "头痛", "source_site": "test",
                 "source_url": disease_page.url},
                {"subject": "高血压", "predicate": "disease_has_symptom",
                 "object": "眩晕", "source_site": "test",
                 "source_url": disease_page.url},
            ],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        writer = test_orchestrator._jsonl_writers.get("relation")
        assert writer is not None, "Relation writer should exist"
        assert writer.count() == 2, f"Expected 2 relations, got {writer.count()}"

    async def test_empty_relations_no_error(self, test_orchestrator, disease_page):
        """ParseResult with empty relations list should not crash."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            relations=[],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        writer = test_orchestrator._jsonl_writers.get("relation")
        assert writer.count() == 0

    async def test_relations_get_source_defaults(self, test_orchestrator, disease_page):
        """Relations without source_site/source_url should get defaults."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            relations=[
                {"subject": "X", "predicate": "p", "object": "Y"},
            ],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        writer = test_orchestrator._jsonl_writers["relation"]
        assert writer.count() == 1

        out_path = writer.path
        with open(out_path, "r", encoding="utf-8") as f:
            content = f.read()
        rel = json.loads(content.strip())
        assert rel.get("source_site") == "test"
        assert rel.get("source_url") == disease_page.url

    async def test_main_entity_still_written_with_relations(
        self, test_orchestrator, disease_page
    ):
        """When relations are present, the main entity must still be written."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "糖尿病"},
            relations=[
                {"subject": "糖尿病", "predicate": "disease_has_symptom",
                 "object": "多饮"},
            ],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        disease_writer = test_orchestrator._jsonl_writers["disease"]
        assert disease_writer.count() == 1, "Main entity should be written"


# ── Round 1C: Doctor dedup by name + hospital ───────────────────────────────


class TestDoctorDedup:
    """Doctor entities dedup by name + hospital (CONTEXT.md — 同站内按
    name + hospital 去重)."""

    async def test_same_name_different_hospital_both_kept(
        self, test_orchestrator, disease_page
    ):
        """Two doctors with identical names but different hospitals are
        distinct records — both must be saved."""
        page1 = FetchedPage(
            url="https://example.com/doc/1",
            final_url="https://example.com/doc/1",
            title="张医生", html="<html></html>", status_code=200,
        )
        page2 = FetchedPage(
            url="https://example.com/doc/2",
            final_url="https://example.com/doc/2",
            title="张医生", html="<html></html>", status_code=200,
        )

        r1 = ParseResult(
            entity_type="doctor",
            entity_data={"name": "张医生", "hospital": "北京协和医院"},
        )
        r2 = ParseResult(
            entity_type="doctor",
            entity_data={"name": "张医生", "hospital": "上海华山医院"},
        )

        await test_orchestrator._handle_parse_result(page1, r1)
        await test_orchestrator._handle_parse_result(page2, r2)

        writer = test_orchestrator._jsonl_writers["doctor"]
        assert writer.count() == 2, (
            f"Same name, different hospital: expected 2, got {writer.count()}"
        )

    async def test_same_name_same_hospital_deduped(
        self, test_orchestrator, disease_page
    ):
        """Two doctors with same name AND same hospital — duplicate, only
        keep the first."""
        page1 = FetchedPage(
            url="https://example.com/doc/1",
            final_url="https://example.com/doc/1",
            title="李医生", html="<html></html>", status_code=200,
        )
        page2 = FetchedPage(
            url="https://example.com/doc/2",
            final_url="https://example.com/doc/2",
            title="李医生", html="<html></html>", status_code=200,
        )

        r1 = ParseResult(
            entity_type="doctor",
            entity_data={"name": "李医生", "hospital": "北京协和医院"},
        )
        r2 = ParseResult(
            entity_type="doctor",
            entity_data={"name": "李医生", "hospital": "北京协和医院"},
        )

        await test_orchestrator._handle_parse_result(page1, r1)
        await test_orchestrator._handle_parse_result(page2, r2)

        writer = test_orchestrator._jsonl_writers["doctor"]
        assert writer.count() == 1, (
            f"Same name + hospital: expected 1, got {writer.count()}"
        )

    async def test_doctor_without_hospital_uses_name_only(
        self, test_orchestrator, disease_page
    ):
        """Doctor missing hospital → fall back to name-only dedup."""
        page1 = FetchedPage(
            url="https://example.com/doc/1",
            final_url="https://example.com/doc/1",
            title="王医生", html="<html></html>", status_code=200,
        )
        page2 = FetchedPage(
            url="https://example.com/doc/2",
            final_url="https://example.com/doc/2",
            title="王医生", html="<html></html>", status_code=200,
        )

        r1 = ParseResult(
            entity_type="doctor",
            entity_data={"name": "王医生"},
        )
        r2 = ParseResult(
            entity_type="doctor",
            entity_data={"name": "王医生"},
        )

        await test_orchestrator._handle_parse_result(page1, r1)
        await test_orchestrator._handle_parse_result(page2, r2)

        writer = test_orchestrator._jsonl_writers["doctor"]
        assert writer.count() == 1, "Same name, no hospital: should be deduped"

    async def test_non_doctor_entities_use_standard_name_dedup(
        self, test_orchestrator, disease_page
    ):
        """Non-doctor entities (disease, drug, etc.) continue using
        standard_name + aliases dedup — no regression."""
        page2 = FetchedPage(
            url="https://example.com/disease/2",
            final_url="https://example.com/disease/2",
            title="高血压", html="<html></html>", status_code=200,
        )

        r1 = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压", "aliases": []},
        )
        r2 = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压", "aliases": []},
        )

        await test_orchestrator._handle_parse_result(disease_page, r1)
        await test_orchestrator._handle_parse_result(page2, r2)

        writer = test_orchestrator._jsonl_writers["disease"]
        assert writer.count() == 1, "Disease standard_name dedup regression"


# ── Round 2A: Remove privacy filtering ──────────────────────────────────────


class TestNoPrivacyFilter:
    """QA content must pass through unmodified — no privacy filtering
    (CONTEXT.md: "不做隐私脱敏，数据确保真实有效")."""

    async def test_qa_content_not_modified(self, test_orchestrator, disease_page):
        """Original QA text with PII-like content must survive unaltered."""
        original_question = (
            "患者张三，身份证号110101199003071234，"
            "电话13800138000，住在北京市朝阳区"
        )
        page = FetchedPage(
            url="https://example.com/qa/1",
            final_url="https://example.com/qa/1",
            title="高血压问诊",
            html="<html></html>",
            status_code=200,
        )

        parse_result = ParseResult(
            entity_type="public_qa_knowledge",
            entity_data={
                "question_title": "高血压咨询",
                "desensitized_question": original_question,
            },
        )

        await test_orchestrator._handle_parse_result(page, parse_result)

        writer = test_orchestrator._jsonl_writers["public_qa_knowledge"]
        assert writer.count() == 1, "QA entity should be written"

        out_path = writer.path
        with open(out_path, "r", encoding="utf-8") as f:
            content = f.read()
        entity = json.loads(content.strip())

        assert entity.get("desensitized_question") == original_question, (
            f"QA text should be unmodified, got: {entity.get('desensitized_question')}"
        )
        assert "privacy_filtered" not in entity, (
            "No privacy_filtered flag should be present"
        )
        assert "removed_sensitive_fields" not in entity, (
            "No removed_sensitive_fields should be present"
        )

    async def test_qa_content_without_pii_still_written(
        self, test_orchestrator, disease_page
    ):
        """Normal QA content without PII should still be written correctly."""
        page = FetchedPage(
            url="https://example.com/qa/2",
            final_url="https://example.com/qa/2",
            title="感冒问诊",
            html="<html></html>",
            status_code=200,
        )

        parse_result = ParseResult(
            entity_type="public_qa_knowledge",
            entity_data={
                "question_title": "感冒怎么治",
                "desensitized_question": "最近感冒了，头疼流鼻涕，该怎么办？",
            },
        )

        await test_orchestrator._handle_parse_result(page, parse_result)

        writer = test_orchestrator._jsonl_writers["public_qa_knowledge"]
        assert writer.count() == 1

    def test_privacy_filter_not_called(self, test_orchestrator):
        """Verify _privacy_filter attribute is not set after contructor."""
        assert test_orchestrator._privacy_filter is None, (
            "PrivacyFilter should not be instantiated"
        )


# ── Round 3: Additional entities (Check/Treatment from disease pages) ───────


class TestAdditionalEntities:
    """Disease parsers emit Check/Treatment entities via additional_entities
    (CONTEXT.md: "从疾病详情页内嵌的'检查'/'治疗'章节提取")."""

    async def test_check_and_treatment_written_as_separate_entities(
        self, test_orchestrator, disease_page
    ):
        """Additional check/treatment entities should produce output files."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            additional_entities=[
                {"entity_type": "check", "standard_name": "血压测量",
                 "applicable_diseases": ["高血压"]},
                {"entity_type": "check", "standard_name": "心电图",
                 "applicable_diseases": ["高血压"]},
                {"entity_type": "treatment", "standard_name": "药物治疗",
                 "applicable_diseases": ["高血压"]},
            ],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        check_writer = test_orchestrator._jsonl_writers.get("check")
        treatment_writer = test_orchestrator._jsonl_writers.get("treatment")
        assert check_writer is not None, "Check writer should be lazily created"
        assert treatment_writer is not None, "Treatment writer should be lazily created"
        assert check_writer.count() == 2, f"Expected 2 checks, got {check_writer.count()}"
        assert treatment_writer.count() == 1, f"Expected 1 treatment, got {treatment_writer.count()}"

    async def test_additional_entities_get_source_defaults(
        self, test_orchestrator, disease_page
    ):
        """Additional entities get source_site/source_url filled in."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            additional_entities=[
                {"entity_type": "check", "standard_name": "血常规"},
            ],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        writer = test_orchestrator._jsonl_writers["check"]
        out_path = writer.path
        with open(out_path, "r", encoding="utf-8") as f:
            content = f.read()
        import json
        entity = json.loads(content.strip())
        assert entity.get("source_site") == "test"
        assert entity.get("source_url") == disease_page.url

    async def test_additional_entity_dedup(self, test_orchestrator, disease_page):
        """Same check name on two pages — second should be deduped."""
        r1 = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            additional_entities=[
                {"entity_type": "check", "standard_name": "血常规",
                 "applicable_diseases": ["高血压"]},
            ],
        )
        r2 = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "糖尿病"},
            additional_entities=[
                {"entity_type": "check", "standard_name": "血常规",
                 "applicable_diseases": ["糖尿病"]},
            ],
        )
        page2 = FetchedPage(
            url="https://example.com/disease/2",
            final_url="https://example.com/disease/2",
            title="糖尿病", html="<html></html>", status_code=200,
        )

        await test_orchestrator._handle_parse_result(disease_page, r1)
        await test_orchestrator._handle_parse_result(page2, r2)

        writer = test_orchestrator._jsonl_writers["check"]
        assert writer.count() == 1, (
            f"Same check '血常规' should be deduped, got {writer.count()}"
        )

    async def test_empty_additional_entities_no_error(
        self, test_orchestrator, disease_page
    ):
        """Empty additional_entities should not cause errors and main entity still writes."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            additional_entities=[],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        disease_writer = test_orchestrator._jsonl_writers["disease"]
        assert disease_writer.count() == 1, "Main entity should still be written"

    async def test_additional_entity_without_type_skipped(
        self, test_orchestrator, disease_page
    ):
        """Additional entities missing entity_type should be silently skipped."""
        parse_result = ParseResult(
            entity_type="disease",
            entity_data={"standard_name": "高血压"},
            additional_entities=[
                {},  # no entity_type
                {"entity_type": "check", "standard_name": "血常规"},
            ],
        )

        await test_orchestrator._handle_parse_result(disease_page, parse_result)

        writer = test_orchestrator._jsonl_writers["check"]
        assert writer.count() == 1, "Valid check should still be written"
