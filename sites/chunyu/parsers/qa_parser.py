"""Parse QA pages from chunyuyisheng.com /pc/qalist/clinicno_{id}/

Typical page structure:
  - h1 or .question-title: question title
  - .question-content or .q-content: patient question description
  - .doctor-answer or .a-content: doctor's structured answer
  - Doctor answer may include sections:
    - 病情分析: medical analysis
    - 指导意见: medical advice
    - 用药建议: medication advice
    - 检查建议: check/examination advice
    - 注意事项: warnings/precautions
    - 就医建议: offline visit advice
"""

from __future__ import annotations

import re
from typing import Optional

from bs4 import BeautifulSoup, Tag

from core.parser.base_parser import BaseParser
from core.extractor.field_helpers import safe_extract, safe_extract_text
from schemas.common import FetchedPage, ParseResult
from schemas.public_qa_knowledge import PublicQaKnowledgeEntity


# ── Answer section label patterns ──────────────────────────────────────────

_ANSWER_SECTION_LABEL_RE = re.compile(
    r"(?:(?:病情)?分析|指导意见|用药建议|检查建议|注意事项|就医建议|"
    r"治疗建议|治疗意见|饮食建议|生活建议|随诊建议)"
)


class QaParser(BaseParser):
    """Parse public QA detail pages from chunyu yisheng."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Return True if page looks like a QA detail page."""
        return "/pc/qalist/" in page.url and page.detected_page_type in (
            "PUBLIC_QA_DETAIL",
            "public_qa_detail",
        )

    def parse(self, page: FetchedPage) -> ParseResult:
        """Extract PublicQaKnowledgeEntity from a QA detail page."""
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # ── Question title ─────────────────────────────────────────────
        question_title = self._extract_question_title(soup)
        if not question_title:
            warnings.append("Could not extract question title")

        # ── Question content (patient description) ─────────────────────
        desensitized_question = self._extract_question_content(soup)

        # ── Related diseases ───────────────────────────────────────────
        related_diseases = self._extract_related_diseases(soup)

        # ── Doctor answer sections ─────────────────────────────────────
        answer_sections = self._extract_answer_sections(soup)

        # ── Departments ────────────────────────────────────────────────
        departments = self._extract_departments(soup)

        # ── Assemble entity ────────────────────────────────────────────
        entity = PublicQaKnowledgeEntity(
            question_title=question_title,
            desensitized_question=desensitized_question,
            related_diseases=related_diseases,
            departments=departments,
            medical_advice=answer_sections.get("medical_advice", []),
            medication_advice=answer_sections.get("medication_advice", []),
            check_advice=answer_sections.get("check_advice", []),
            offline_visit_advice=answer_sections.get("offline_visit_advice"),
            risk_warnings=answer_sections.get("risk_warnings", []),
            privacy_filtered=False,
            source_site=self.parser_name,
            source_url=page.url,
        )

        return ParseResult(
            entity_type="public_qa_knowledge",
            entity_data=entity.model_dump(),
            warnings=warnings,
            confidence=1.0,
        )

    # ── Private extraction helpers ─────────────────────────────────────────

    @staticmethod
    def _extract_question_title(soup: BeautifulSoup) -> str:
        """Extract question title from h1, .question-title, or page title."""
        for selector in (
            "h1",
            ".question-title",
            ".qa-title",
            ".q-title",
            ".consult-title",
        ):
            text = safe_extract_text(soup, selector)
            if text:
                return text

        # Fallback: page title
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)
            for suffix in ("_春雨医生", "- 春雨医生", "| 春雨医生", "- 问医生", "_问医生"):
                title = title.replace(suffix, "").strip()
            if title:
                return title

        return ""

    @staticmethod
    def _extract_question_content(soup: BeautifulSoup) -> Optional[str]:
        """Extract the patient's question/description content."""
        for selector in (
            ".question-content",
            ".q-content",
            ".qa-content",
            ".question-desc",
            ".patient-desc",
            ".patient-question",
            ".consult-content",
        ):
            text = safe_extract(soup, selector)
            if text:
                return text

        # Fallback: look for text before the answer section
        answer_area = soup.select_one(
            ".doctor-answer, .doctor-reply, .answer, .a-content, .reply-content"
        )
        if answer_area:
            # Everything before the answer is the question
            prev = answer_area.find_previous("div")
            if prev:
                text = prev.get_text(strip=True)
                if text:
                    return text

        return None

    def _extract_answer_sections(self, soup: BeautifulSoup) -> dict[str, object]:
        """Extract structured sections from the doctor's answer.

        Returns dict with keys: medical_advice, medication_advice, check_advice,
        offline_visit_advice, risk_warnings.
        """
        sections: dict[str, object] = {}

        # Find the answer content area
        answer_el = None
        for selector in (
            ".doctor-answer",
            ".doctor-reply",
            ".answer-content",
            ".a-content",
            ".reply-content",
            ".answer",
            ".qalist-detail-answer",
        ):
            answer_el = soup.select_one(selector)
            if answer_el:
                break

        if answer_el is None:
            return sections

        answer_text = answer_el.get_text(separator="\n", strip=True)

        # Try to split by section headings
        parts = self._split_by_section_headings(answer_el)

        if parts:
            section_map = {
                "病情分析": "medical_analysis",
                "分析": "medical_analysis",
                "指导意见": "medical_advice",
                "治疗建议": "medical_advice",
                "治疗意见": "medical_advice",
                "用药建议": "medication_advice",
                "用药指导": "medication_advice",
                "检查建议": "check_advice",
                "注意事项": "risk_warnings",
                "就医建议": "offline_visit_advice",
            }

            medical_advice_parts: list[str] = []
            for label, content in parts.items():
                mapped = section_map.get(label, "")
                if mapped == "medical_advice" or mapped == "medical_analysis":
                    medical_advice_parts.append(content)
                elif mapped == "medication_advice":
                    sections.setdefault("medication_advice", []).append(content)
                elif mapped == "check_advice":
                    sections.setdefault("check_advice", []).append(content)
                elif mapped == "risk_warnings":
                    sections.setdefault("risk_warnings", []).append(content)
                elif mapped == "offline_visit_advice":
                    sections["offline_visit_advice"] = content
                else:
                    # Unmapped section, treat as medical advice
                    medical_advice_parts.append(content)

            if medical_advice_parts:
                sections["medical_advice"] = medical_advice_parts
        else:
            # No section headings found — treat entire answer as medical advice
            if answer_text:
                sections["medical_advice"] = [answer_text]

        return sections

    @staticmethod
    def _split_by_section_headings(el: Tag) -> dict[str, str]:
        """Split answer element content by section heading labels.

        Returns dict of {heading_label: content_text}.
        """
        result: dict[str, str] = {}

        # Collect direct child elements that contain text
        children: list[Tag] = [
            child
            for child in el.children
            if isinstance(child, Tag)
        ]

        if not children:
            return result

        # Find heading boundaries by checking text of each child
        sections: list[tuple[str, list[Tag]]] = []
        current_label = "_preamble"
        current_children: list[Tag] = []

        for child in children:
            text = child.get_text(strip=True)
            # Check if this child is or contains a section heading
            if _ANSWER_SECTION_LABEL_RE.match(text) and len(text) <= 30:
                # This child might be a heading itself, or contain heading+content
                # Try to split heading from content within the same child
                match = _ANSWER_SECTION_LABEL_RE.match(text)
                heading_text = match.group()
                remaining = text[match.end():].lstrip(":：")
                if current_children:
                    sections.append((current_label, current_children))
                current_label = heading_text.rstrip(":：")
                current_children = []
                if remaining:
                    # Create a synthetic tag for the remaining content
                    wrapper = BeautifulSoup("", "lxml").new_tag("span")
                    wrapper.string = remaining
                    current_children.append(wrapper)
            else:
                # Check if child starts with a heading element inside it
                inner_heading = child.find(["strong", "b", "h4"])
                if inner_heading:
                    inner_text = inner_heading.get_text(strip=True)
                    if _ANSWER_SECTION_LABEL_RE.match(inner_text) and len(inner_text) <= 20:
                        # This child has a heading + content
                        if current_children:
                            sections.append((current_label, current_children))
                        current_label = inner_text.rstrip(":：")
                        current_children = []
                        # Extract content after the inner heading
                        remaining_text = child.get_text(strip=True)[len(inner_text):].lstrip(":：").strip()
                        if remaining_text:
                            wrapper = BeautifulSoup("", "lxml").new_tag("span")
                            wrapper.string = remaining_text
                            current_children.append(wrapper)
                        continue
                current_children.append(child)

        # Don't forget the last section
        if current_children:
            sections.append((current_label, current_children))

        # Build result
        for label, tags in sections:
            combined = "\n".join(t.get_text(strip=True) for t in tags if t.get_text(strip=True))
            if label == "_preamble":
                if combined:
                    result["病情分析"] = combined
            else:
                if combined:
                    result[label] = combined

        return result

    @staticmethod
    def _extract_related_diseases(soup: BeautifulSoup) -> list[str]:
        """Extract related disease names from the QA page."""
        diseases: list[str] = []

        # Look for disease tags/badges
        for selector in (
            ".disease-tag",
            ".tag-list a",
            ".disease-tags a",
            ".related-disease a",
            ".tag",
        ):
            for el in soup.select(selector):
                text = el.get_text(strip=True)
                if text and text not in diseases:
                    diseases.append(text)

        # Look for "相关疾病" section
        for heading in soup.find_all(["h3", "h4", "strong", "b"]):
            text = heading.get_text(strip=True)
            if re.search(r"相关疾病|疾病标签", text):
                sibling = heading.find_next_sibling()
                if sibling and sibling.name in ("div", "ul", "p"):
                    for a in sibling.find_all("a"):
                        link_text = a.get_text(strip=True)
                        if link_text and link_text not in diseases:
                            diseases.append(link_text)

        return diseases

    @staticmethod
    def _extract_departments(soup: BeautifulSoup) -> list[str]:
        """Extract department names associated with this QA."""
        departments: list[str] = []

        for selector in (".qa-department", ".department-tag", ".keshi-tag"):
            for el in soup.select(selector):
                text = el.get_text(strip=True)
                if text:
                    departments.append(text)

        return departments
