"""Tests for PrivacyFilter — PII detection and redaction."""

from core.privacy.filter import PrivacyFilter, REDACTION_MARKER


class TestPrivacyFilter:
    def setup_method(self):
        self.filter = PrivacyFilter()

    def test_detects_phone_number(self):
        result = self.filter.filter_qa_content("请联系我13812345678")
        assert result.filtered
        assert "phone" in result.removed_fields
        assert "13812345678" not in result.text

    def test_detects_id_card(self):
        result = self.filter.filter_qa_content("身份证号是110101199001011234")
        assert result.filtered
        assert "id_card" in result.removed_fields

    def test_detects_email(self):
        result = self.filter.filter_qa_content("邮箱 test@example.com 联系")
        assert result.filtered
        assert "email" in result.removed_fields

    def test_no_pii_returns_original(self):
        text = "感冒了应该吃什么药？需要注意什么？"
        result = self.filter.filter_qa_content(text)
        assert not result.filtered
        assert result.text == text

    def test_empty_text(self):
        result = self.filter.filter_qa_content("")
        assert not result.filtered
        assert result.text == ""

    def test_multiple_pii_types(self):
        result = self.filter.filter_qa_content(
            "患者13812345678，身份证110101199001011234，邮箱a@b.com"
        )
        assert result.filtered
        assert len(result.removed_fields) >= 3

    def test_redaction_marker_appears(self):
        result = self.filter.filter_qa_content("电话13812345678")
        assert REDACTION_MARKER in result.text

    def test_detects_landline(self):
        result = self.filter.filter_qa_content("拨打010-12345678咨询")
        assert result.filtered
        assert "landline" in result.removed_fields or "phone" in result.removed_fields


class TestPatientGroupExtraction:
    def setup_method(self):
        self.filter = PrivacyFilter()

    def test_detects_child(self):
        group = self.filter.extract_generalized_patient_group("我家宝宝3岁，感冒了怎么办")
        assert "儿童" in group

    def test_detects_elderly(self):
        group = self.filter.extract_generalized_patient_group("老人高血压怎么控制")
        assert "老年人" in group

    def test_detects_male(self):
        group = self.filter.extract_generalized_patient_group("男，30岁，头痛")
        assert "男性" in group

    def test_detects_female(self):
        group = self.filter.extract_generalized_patient_group("女，怀孕期间感冒")
        assert "女性" in group

    def test_no_group_detected(self):
        group = self.filter.extract_generalized_patient_group("感冒了怎么办")
        assert group is None
