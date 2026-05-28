"""Privacy filter for QA content — detects and redacts PII.

Per requirements section 6.3:
  - Remove patient nicknames (not implemented — requires NER)
  - Remove phone numbers
  - Remove ID card numbers
  - Remove precise addresses
  - Remove medical record numbers
  - Age/gender are NOT removed but flagged for generalization

The filter marks content as privacy_filtered=True and tracks which
sensitive field types were detected/removed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from loguru import logger

from core.privacy.patterns import ALL_PATTERNS


REDACTION_MARKER = "[已脱敏]"


@dataclass
class PrivacyResult:
    text: str
    filtered: bool = False
    removed_fields: list[str] = field(default_factory=list)
    found_count: int = 0


class PrivacyFilter:
    """Detect and redact sensitive information from QA content."""

    def __init__(self):
        self._patterns = ALL_PATTERNS

    def filter_qa_content(self, raw_text: str) -> PrivacyResult:
        """Scan and redact PII from QA question/answer text.

        Args:
            raw_text: The raw text to scan (question or answer).

        Returns:
            PrivacyResult with filtered text and metadata.
        """
        if not raw_text:
            return PrivacyResult(text="")

        result = PrivacyResult(text=raw_text)
        text = raw_text

        for field_name, pattern in self._patterns.items():
            if pattern.search(text):
                count = len(pattern.findall(text))
                text = pattern.sub(REDACTION_MARKER, text)
                result.removed_fields.append(field_name)
                result.found_count += count
                logger.debug(
                    f"[privacy] detected {field_name}: {count} occurrence(s)"
                )

        if result.removed_fields:
            result.filtered = True
            result.text = text

        return result

    def extract_generalized_patient_group(self, question_text: str) -> str | None:
        """Try to extract a generalized patient group label from question text.

        Looks for age/gender keywords and maps to generalized categories:
        "儿童", "青少年", "成年男性", "成年女性", "老年人", etc.
        """
        text = question_text.lower()
        age_groups = []

        if any(k in text for k in ("宝宝", "婴儿", "新生儿", "幼儿", "小孩", "孩子", "儿童", "小儿")):
            age_groups.append("儿童")
        if any(k in text for k in ("青少年", "青春期", "少年")):
            age_groups.append("青少年")
        if any(k in text for k in ("男", "先生")):
            age_groups.append("男性")
        if any(k in text for k in ("女", "女士", "太太", "孕妇", "产妇")):
            age_groups.append("女性")
        if any(k in text for k in ("老人", "老年", "高龄")):
            age_groups.append("老年人")
        if any(k in text for k in ("成人", "大人")):
            if "儿童" not in age_groups:
                age_groups.append("成人")

        return "、".join(age_groups) if age_groups else None
