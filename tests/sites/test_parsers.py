"""Tests for site-specific parsers with HTML fixture data.

Covers parsers for all 4 target sites: haodf, chunyu, weiyi, jiankang160.
"""

from __future__ import annotations

import pytest

from schemas.common import FetchedPage, PageTypeEnum


# ═══════════════════════════════════════════════════════════════════════════
# Fixtures: realistic HTML snippets for each site
# ═══════════════════════════════════════════════════════════════════════════


def _make_page(url: str, html: str, page_type: PageTypeEnum = PageTypeEnum.UNKNOWN) -> FetchedPage:
    return FetchedPage(
        url=url,
        final_url=url,
        title="",
        html=html,
        status_code=200,
        detected_page_type=page_type,
    )


# ── Haodf fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def haodf_disease_html() -> str:
    return """<html><body>
<h1>高血压</h1>
<div class="disease-info">
  <table class="disease-info">
    <tr><th>别称</th><td>高血压症、血压升高</td></tr>
    <tr><th>就诊科室</th><td>心内科、内分泌科</td></tr>
    <tr><th>常见症状</th><td>头晕、头痛、心悸、耳鸣</td></tr>
  </table>
</div>
<h2>概述</h2>
<p>高血压是一种常见的慢性疾病，以体循环动脉血压持续升高为主要特征。</p>
<h2>病因</h2>
<p>遗传因素、高盐饮食、肥胖、精神压力等。</p>
<h2>症状</h2>
<p>头痛、眩晕、胸闷、心悸、耳鸣、乏力。</p>
<h2>检查</h2>
<p>血压测量，尿常规，肾功能检查，心电图。</p>
<h2>治疗</h2>
<p>生活方式干预，药物治疗。</p>
<h2>预防</h2>
<p>低盐饮食，适量运动。</p>
<h2>用药</h2>
<p>降压药、利尿剂。</p>
<h2>并发症</h2>
<p>冠心病、脑卒中、肾衰竭。</p>
<h2>相关疾病</h2>
<a href="/citiao/jibing-xzb.htm">心脏病</a>
<a href="/citiao/jibing-tnb.htm">糖尿病</a>
</body></html>"""


@pytest.fixture
def haodf_qa_html() -> str:
    return """<html><body>
<div class="qa-detail">
  <h1>高血压患者可以吃阿司匹林吗？</h1>
  <div class="qa-question">
    <p>患者男性，45岁，确诊高血压3年，目前服用降压药。想咨询是否可以同时服用阿司匹林？</p>
  </div>
  <div class="qa-answer">
    <div class="doctor-advice">
      <h3>医学建议</h3>
      <p>高血压患者可以考虑服用小剂量阿司匹林用于预防心血管事件，但需在医生指导下使用。</p>
    </div>
    <div class="medication-advice">
      <h3>用药建议</h3>
      <p>建议服用肠溶阿司匹林片，每日100mg，饭后服用以减少胃部刺激。</p>
    </div>
    <div class="check-advice">
      <h3>检查建议</h3>
      <p>建议定期检查血常规和凝血功能。</p>
    </div>
  </div>
</div>
</body></html>"""


@pytest.fixture
def haodf_drug_html() -> str:
    return """<html><body>
<h1>硝苯地平</h1>
<div class="drug-info">
  <table>
    <tr><th>通用名</th><td>硝苯地平</td></tr>
    <tr><th>商品名</th><td>心痛定、拜新同</td></tr>
    <tr><th>适应症</th><td>高血压、冠心病、心绞痛</td></tr>
    <tr><th>用法用量</th><td>口服，一次10-20mg，一日3次</td></tr>
    <tr><th>禁忌</th><td>对本品过敏者禁用</td></tr>
    <tr><th>不良反应</th><td>头痛、面部潮红、踝部水肿</td></tr>
  </table>
</div>
</body></html>"""


@pytest.fixture
def haodf_doctor_html() -> str:
    return """<html><body>
<h1>张医生</h1>
<div class="doctor-card">
  <table>
    <tr><th>姓名</th><td>张医生</td></tr>
    <tr><th>医院</th><td>北京协和医院</td></tr>
    <tr><th>科室</th><td>心内科</td></tr>
    <tr><th>职称</th><td>主任医师</td></tr>
    <tr><th>擅长</th><td>高血压、冠心病、心力衰竭的诊治</td></tr>
  </table>
</div>
</body></html>"""


# ── Chunyu fixtures ─────────────────────────────────────────────────────────

@pytest.fixture
def chunyu_disease_html() -> str:
    return """<html><body>
<h1>高血压</h1>
<div class="disease-summary"><p>高血压是以血压升高为主要特征的慢性疾病。</p></div>
<h2>疾病介绍</h2><p>高血压是一种常见内科疾病，患病率逐年上升。</p>
<h2>常见病因</h2><p>遗传、高盐饮食、肥胖、精神紧张。</p>
<h2>常见症状</h2><p>头痛、头晕、耳鸣、心悸、失眠。</p>
<h2>检查方式</h2><p>血压测量、24h动态血压监测、超声心动图。</p>
<h2>治疗方式</h2><p>生活方式改变、药物治疗。</p>
<h2>预防措施</h2><p>低盐低脂饮食、规律运动、定期体检。</p>
<h2>并发症</h2><p>脑出血、心力衰竭、肾功能衰竭。</p>
</body></html>"""


@pytest.fixture
def chunyu_qa_html() -> str:
    return """<html><body>
<div class="qa-detail">
  <h1 class="question-title">感冒药可以和退烧药一起吃吗？</h1>
  <div class="question-detail">患者男性，25岁，感冒发烧。</div>
  <div class="answer-content">
    <div class="answer-section">
      <h3>病情分析</h3>
      <p>感冒药和退烧药部分成分可能重叠，不建议同时服用。</p>
    </div>
    <div class="answer-section">
      <h3>用药建议</h3>
      <p>建议间隔4-6小时服用。</p>
    </div>
  </div>
</div>
</body></html>"""


# ── Weiyi fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def weiyi_disease_html() -> str:
    return """<html><body>
<h1 class="disease-name">高血压</h1>
<div class="disease-detail">
  <table class="info-table">
    <tr><td class="label">别名</td><td class="value">高血压病、血压高</td></tr>
    <tr><td class="label">科室</td><td class="value">心内科</td></tr>
    <tr><td class="label">症状</td><td class="value">头晕、头痛</td></tr>
  </table>
</div>
<h2>概述</h2><p>高血压是常见的慢性心血管疾病。</p>
<h2>病因</h2><p>遗传与环境因素共同作用。</p>
</body></html>"""


@pytest.fixture
def weiyi_drug_html() -> str:
    return """<html><body>
<h1>硝苯地平</h1>
<div class="drug-info">
  <table>
    <tr><td class="label">药品名称</td><td class="value">硝苯地平</td></tr>
    <tr><td class="label">适应症</td><td class="value">高血压、心绞痛</td></tr>
    <tr><td class="label">用法用量</td><td class="value">口服，一次10mg，一日3次</td></tr>
  </table>
</div>
</body></html>"""


@pytest.fixture
def weiyi_doctor_html() -> str:
    return """<html><body>
<h1>张医生医生</h1>
<div class="doctor-info">
  <p><strong>医院：</strong>北京协和医院</p>
  <p><strong>科室：</strong>心内科</p>
  <p><strong>职称：</strong>主任医师</p>
  <p><strong>擅长：</strong>高血压、冠心病诊治</p>
</div>
</body></html>"""


# ── Jiankang160 fixtures ────────────────────────────────────────────────────

@pytest.fixture
def jk160_disease_html() -> str:
    return """<html><body>
<h1>高血压</h1>
<div class="detail-con">
  <table class="info-table">
    <tr><td class="t">别名</td><td class="c">高血压病</td></tr>
    <tr><td class="t">就诊科室</td><td class="c">心内科</td></tr>
    <tr><td class="t">英文名称</td><td class="c">Hypertension</td></tr>
  </table>
  <h2>概述</h2>
  <p>高血压是最常见的慢性病之一。</p>
  <h2>病因</h2>
  <p>遗传因素、环境因素共同作用。</p>
  <h2>症状</h2>
  <p>头晕、头痛、心悸、耳鸣。</p>
</div>
</body></html>"""


@pytest.fixture
def jk160_symptom_html() -> str:
    return """<html><body>
<h1>头痛</h1>
<div class="detail-con">
  <table class="info-table">
    <tr><td class="t">别名</td><td class="c">头疼</td></tr>
    <tr><td class="t">就诊科室</td><td class="c">神经内科、心内科</td></tr>
    <tr><td class="t">常见病因</td><td class="c">高血压、偏头痛、颈椎病</td></tr>
  </table>
  <h2>概述</h2>
  <p>头痛是常见的临床症状。</p>
</div>
</body></html>"""


@pytest.fixture
def jk160_drug_html() -> str:
    return """<html><body>
<h1>硝苯地平</h1>
<div class="detail-con">
  <table class="info-table">
    <tr><td class="t">通用名</td><td class="c">硝苯地平</td></tr>
    <tr><td class="t">适应症</td><td class="c">高血压、冠心病</td></tr>
    <tr><td class="t">禁忌</td><td class="c">过敏者禁用</td></tr>
  </table>
</div>
</body></html>"""


@pytest.fixture
def jk160_check_html() -> str:
    return """<html><body>
<h1>血压测量</h1>
<div class="detail-con">
  <table class="info-table">
    <tr><td class="t">别名</td><td class="c">测血压</td></tr>
    <tr><td class="t">检查目的</td><td class="c">评估血压水平</td></tr>
    <tr><td class="t">注意事项</td><td class="c">测量前需休息5分钟</td></tr>
  </table>
  <h2>概述</h2>
  <p>血压测量是最基本的心血管检查项目。</p>
</div>
</body></html>"""


# ═══════════════════════════════════════════════════════════════════════════
# Haodf parser tests
# ═══════════════════════════════════════════════════════════════════════════

class TestHaodfDiseaseParser:
    def test_can_parse_disease_url(self, haodf_disease_html):
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", haodf_disease_html)
        assert parser.can_parse(page) is True

    def test_can_parse_rejects_non_disease(self):
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/doctor/123.htm", "<html></html>")
        assert parser.can_parse(page) is False

    def test_parse_extracts_name(self, haodf_disease_html):
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", haodf_disease_html)
        result = parser.parse(page)
        assert result.entity_type == "disease"
        assert result.entity_data["standard_name"] == "高血压"
        assert result.confidence >= 0.5

    def test_parse_extracts_aliases(self, haodf_disease_html):
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", haodf_disease_html)
        result = parser.parse(page)
        aliases = result.entity_data.get("aliases", [])
        assert "高血压症" in aliases or "血压升高" in aliases

    def test_parse_extracts_sections(self, haodf_disease_html):
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", haodf_disease_html)
        result = parser.parse(page)
        data = result.entity_data
        assert data.get("summary") is not None or data.get("summary") == ""
        assert data.get("symptoms")  # should have symptoms

    def test_parse_extracts_related_diseases(self, haodf_disease_html):
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", haodf_disease_html)
        result = parser.parse(page)
        related = result.entity_data.get("related_diseases", [])
        assert any("心脏病" in d or "糖尿病" in d for d in related)

    def test_parse_emits_additional_check_treatment_entities(self, haodf_disease_html):
        """Disease parser populates additional_entities with Check/Treatment dicts."""
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", haodf_disease_html)
        result = parser.parse(page)

        additional = result.additional_entities
        check_entities = [e for e in additional if e.get("entity_type") == "check"]
        treatment_entities = [e for e in additional if e.get("entity_type") == "treatment"]

        assert len(check_entities) >= 1, (
            f"Expected at least 1 check entity, got {len(check_entities)}"
        )
        assert len(treatment_entities) >= 1, (
            f"Expected at least 1 treatment entity, got {len(treatment_entities)}"
        )

        # Verify check entity has required fields
        ck = check_entities[0]
        assert ck["standard_name"], "Check must have standard_name"
        assert "高血压" in ck.get("applicable_diseases", []), (
            "Check should reference the disease"
        )

        # Verify treatment entity has required fields
        tr = treatment_entities[0]
        assert tr["standard_name"], "Treatment must have standard_name"
        assert "高血压" in tr.get("applicable_diseases", []), (
            "Treatment should reference the disease"
        )


class TestHaodfQaParser:
    def test_can_parse_qa_url(self, haodf_qa_html):
        from sites.haodf.parsers.qa_parser import HaodfQaParser
        parser = HaodfQaParser()
        page = _make_page("https://www.haodf.com/bingcheng/abc.htm", haodf_qa_html)
        assert parser.can_parse(page) is True

    def test_can_parse_rejects_non_qa(self):
        from sites.haodf.parsers.qa_parser import HaodfQaParser
        parser = HaodfQaParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", "<html></html>")
        assert parser.can_parse(page) is False

    def test_parse_extracts_question(self, haodf_qa_html):
        from sites.haodf.parsers.qa_parser import HaodfQaParser
        parser = HaodfQaParser()
        page = _make_page("https://www.haodf.com/bingcheng/abc.htm", haodf_qa_html)
        result = parser.parse(page)
        assert result.entity_type == "public_qa_knowledge"
        data = result.entity_data
        assert "阿司匹林" in data.get("question_title", "")

    def test_parse_returns_entity_data(self, haodf_qa_html):
        from sites.haodf.parsers.qa_parser import HaodfQaParser
        parser = HaodfQaParser()
        page = _make_page("https://www.haodf.com/bingcheng/abc.htm", haodf_qa_html)
        result = parser.parse(page)
        assert result.entity_data is not None
        assert result.entity_type == "public_qa_knowledge"


class TestHaodfDrugParser:
    def test_can_parse_drug_url(self, haodf_drug_html):
        from sites.haodf.parsers.drug_parser import HaodfDrugParser
        parser = HaodfDrugParser()
        page = _make_page("https://www.haodf.com/citiao/yaopin-xbdp.htm", haodf_drug_html)
        assert parser.can_parse(page) is True

    def test_can_parse_rejects_non_drug(self):
        from sites.haodf.parsers.drug_parser import HaodfDrugParser
        parser = HaodfDrugParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-gxy.htm", "<html></html>")
        assert parser.can_parse(page) is False

    def test_parse_extracts_name(self, haodf_drug_html):
        from sites.haodf.parsers.drug_parser import HaodfDrugParser
        parser = HaodfDrugParser()
        page = _make_page("https://www.haodf.com/citiao/yaopin-xbdp.htm", haodf_drug_html)
        result = parser.parse(page)
        assert result.entity_type == "drug"
        assert result.entity_data["standard_name"] == "硝苯地平"


class TestHaodfDoctorParser:
    def test_can_parse_doctor_url(self, haodf_doctor_html):
        from sites.haodf.parsers.doctor_parser import HaodfDoctorParser
        parser = HaodfDoctorParser()
        page = _make_page("https://www.haodf.com/doctor/123.htm", haodf_doctor_html)
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, haodf_doctor_html):
        from sites.haodf.parsers.doctor_parser import HaodfDoctorParser
        parser = HaodfDoctorParser()
        page = _make_page("https://www.haodf.com/doctor/123.htm", haodf_doctor_html)
        result = parser.parse(page)
        assert result.entity_type == "doctor"
        assert "张医生" in result.entity_data.get("name", "")


# ═══════════════════════════════════════════════════════════════════════════
# Chunyu parser tests
# ═══════════════════════════════════════════════════════════════════════════

class TestChunyuDiseaseParser:
    def test_can_parse_disease_url(self, chunyu_disease_html):
        from sites.chunyu.parsers.disease_parser import DiseaseParser
        parser = DiseaseParser()
        page = _make_page(
            "https://chunyuyisheng.com/pc/disease/123/",
            chunyu_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_can_parse_rejects_non_disease(self):
        from sites.chunyu.parsers.disease_parser import DiseaseParser
        parser = DiseaseParser()
        page = _make_page(
            "https://chunyuyisheng.com/pc/qalist/abc",
            "<html></html>",
            PageTypeEnum.PUBLIC_QA_DETAIL,
        )
        assert parser.can_parse(page) is False

    def test_parse_extracts_name(self, chunyu_disease_html):
        from sites.chunyu.parsers.disease_parser import DiseaseParser
        parser = DiseaseParser()
        page = _make_page(
            "https://chunyuyisheng.com/pc/disease/123/",
            chunyu_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "disease"
        assert result.entity_data.get("standard_name") == "高血压"

    def test_parse_extracts_sections(self, chunyu_disease_html):
        from sites.chunyu.parsers.disease_parser import DiseaseParser
        parser = DiseaseParser()
        page = _make_page(
            "https://chunyuyisheng.com/pc/disease/123/",
            chunyu_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        result = parser.parse(page)
        data = result.entity_data
        assert data.get("summary") is not None


class TestChunyuQaParser:
    def test_can_parse_qa_url(self, chunyu_qa_html):
        from sites.chunyu.parsers.qa_parser import QaParser
        parser = QaParser()
        page = _make_page(
            "https://chunyuyisheng.com/pc/qalist/abc",
            chunyu_qa_html,
            PageTypeEnum.PUBLIC_QA_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_question(self, chunyu_qa_html):
        from sites.chunyu.parsers.qa_parser import QaParser
        parser = QaParser()
        page = _make_page(
            "https://chunyuyisheng.com/pc/qalist/abc",
            chunyu_qa_html,
            PageTypeEnum.PUBLIC_QA_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "public_qa_knowledge"
        assert "感冒" in result.entity_data.get("question_title", "")


# ═══════════════════════════════════════════════════════════════════════════
# Weiyi parser tests
# ═══════════════════════════════════════════════════════════════════════════

class TestWeiyiDiseaseParser:
    def test_can_parse_disease_url(self, weiyi_disease_html):
        from sites.weiyi.parsers.disease_parser import WeiyiDiseaseParser
        parser = WeiyiDiseaseParser()
        page = _make_page(
            "https://wedic.guahao.com/word/123456",
            weiyi_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, weiyi_disease_html):
        from sites.weiyi.parsers.disease_parser import WeiyiDiseaseParser
        parser = WeiyiDiseaseParser()
        page = _make_page(
            "https://wedic.guahao.com/word/123456",
            weiyi_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "disease"
        assert result.entity_data.get("standard_name") == "高血压"


class TestWeiyiDrugParser:
    def test_can_parse_drug_url(self, weiyi_drug_html):
        from sites.weiyi.parsers.drug_parser import WeiyiDrugParser
        parser = WeiyiDrugParser()
        page = _make_page(
            "https://wedic.guahao.com/word/drug/789",
            weiyi_drug_html,
            PageTypeEnum.DRUG_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, weiyi_drug_html):
        from sites.weiyi.parsers.drug_parser import WeiyiDrugParser
        parser = WeiyiDrugParser()
        page = _make_page(
            "https://wedic.guahao.com/word/drug/789",
            weiyi_drug_html,
            PageTypeEnum.DRUG_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "drug"
        assert result.entity_data.get("standard_name") is not None


class TestWeiyiDoctorParser:
    def test_can_parse_doctor_url(self, weiyi_doctor_html):
        from sites.weiyi.parsers.doctor_parser import WeiyiDoctorParser
        parser = WeiyiDoctorParser()
        page = _make_page(
            "https://wedic.guahao.com/word/doctor/456",
            weiyi_doctor_html,
            PageTypeEnum.DOCTOR_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, weiyi_doctor_html):
        from sites.weiyi.parsers.doctor_parser import WeiyiDoctorParser
        parser = WeiyiDoctorParser()
        page = _make_page(
            "https://wedic.guahao.com/word/doctor/456",
            weiyi_doctor_html,
            PageTypeEnum.DOCTOR_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "doctor"
        assert "张医生" in result.entity_data.get("name", "")


# ═══════════════════════════════════════════════════════════════════════════
# Jiankang160 parser tests
# ═══════════════════════════════════════════════════════════════════════════

class TestJiankang160DiseaseParser:
    def test_can_parse_disease_url(self, jk160_disease_html):
        from sites.jiankang160.parsers.disease_parser import Jiankang160DiseaseParser
        parser = Jiankang160DiseaseParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=123",
            jk160_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_can_parse_rejects_non_disease(self):
        from sites.jiankang160.parsers.disease_parser import Jiankang160DiseaseParser
        parser = Jiankang160DiseaseParser()
        page = _make_page(
            "https://disease.91160.com/index.html",
            "<html></html>",
            PageTypeEnum.INDEX,
        )
        assert parser.can_parse(page) is False

    def test_parse_extracts_name(self, jk160_disease_html):
        from sites.jiankang160.parsers.disease_parser import Jiankang160DiseaseParser
        parser = Jiankang160DiseaseParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=123",
            jk160_disease_html,
            PageTypeEnum.DISEASE_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "disease"
        assert result.entity_data.get("standard_name") == "高血压"


class TestJiankang160SymptomParser:
    def test_can_parse_symptom_url(self, jk160_symptom_html):
        from sites.jiankang160.parsers.symptom_parser import Jiankang160SymptomParser
        parser = Jiankang160SymptomParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=456",
            jk160_symptom_html,
            PageTypeEnum.SYMPTOM_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, jk160_symptom_html):
        from sites.jiankang160.parsers.symptom_parser import Jiankang160SymptomParser
        parser = Jiankang160SymptomParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=456",
            jk160_symptom_html,
            PageTypeEnum.SYMPTOM_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "symptom"
        assert result.entity_data.get("standard_name") == "头痛"


class TestJiankang160DrugParser:
    def test_can_parse_drug_url(self, jk160_drug_html):
        from sites.jiankang160.parsers.drug_parser import Jiankang160DrugParser
        parser = Jiankang160DrugParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=789",
            jk160_drug_html,
            PageTypeEnum.DRUG_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, jk160_drug_html):
        from sites.jiankang160.parsers.drug_parser import Jiankang160DrugParser
        parser = Jiankang160DrugParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=789",
            jk160_drug_html,
            PageTypeEnum.DRUG_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "drug"
        assert result.entity_data.get("standard_name") == "硝苯地平"


class TestJiankang160CheckParser:
    def test_can_parse_check_url(self, jk160_check_html):
        from sites.jiankang160.parsers.check_parser import Jiankang160CheckParser
        parser = Jiankang160CheckParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=101",
            jk160_check_html,
            PageTypeEnum.CHECK_DETAIL,
        )
        assert parser.can_parse(page) is True

    def test_parse_extracts_name(self, jk160_check_html):
        from sites.jiankang160.parsers.check_parser import Jiankang160CheckParser
        parser = Jiankang160CheckParser()
        page = _make_page(
            "https://disease.91160.com/list.html?id=101",
            jk160_check_html,
            PageTypeEnum.CHECK_DETAIL,
        )
        result = parser.parse(page)
        assert result.entity_type == "check"
        assert result.entity_data.get("standard_name") == "血压测量"


# ═══════════════════════════════════════════════════════════════════════════
# Edge case tests
# ═══════════════════════════════════════════════════════════════════════════

class TestParserEdgeCases:
    def test_disease_parser_empty_html_returns_error(self):
        """Parsers should handle empty HTML gracefully."""
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page("https://www.haodf.com/citiao/jibing-test.htm", "")
        result = parser.parse(page)
        # Should return a result even with empty HTML
        assert result is not None
        assert result.entity_type == "disease"

    def test_parser_handle_malformed_html(self):
        """Parsers should handle malformed HTML gracefully."""
        from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
        parser = HaodfDiseaseParser()
        page = _make_page(
            "https://www.haodf.com/citiao/jibing-test.htm",
            "<h1>Test</h1><p>Unclosed paragraph</div>",
        )
        result = parser.parse(page)
        assert result is not None
        assert result.entity_type == "disease"
