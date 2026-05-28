"""Public QA Knowledge parser for haodf.com /bingcheng/{id}.htm pages.

Haodf QA page structure:
  h1 or .qa-title — question title
  .qa-q or question section — desensitized_question (patient's question)
  .qa-a or answer section — doctor's answer
  Answer may contain structured advice subsections (medical, medication, check, offline visit)
  Breadcrumb or tags — question topic
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from core.extractor.field_helpers import (
    extract_breadcrumb,
    safe_extract,
    safe_extract_text,
)
from core.extractor.text_cleaner import clean_html
from core.parser.base_parser import BaseParser
from schemas.common import FetchedPage, ParseResult, ProvenanceInfo
from schemas.public_qa_knowledge import PublicQaKnowledgeEntity


_QA_URL_RE = re.compile(r"/bingcheng/")

# Disease name patterns for extracting mentioned diseases from answer text
_DISEASE_HINT_KEYWORDS = [
    "病", "炎", "症", "感染", "肿瘤", "癌", "瘤", "结节",
    "增生", "坏死", "梗死", "出血",
]

_ADVICE_SECTION_LABELS: dict[str, str] = {
    "medical_advice": "医学建议|治疗建议|治疗方案|处理建议",
    "medication_advice": "用药建议|药物治疗|用药指导|药物推荐",
    "check_advice": "检查建议|相关检查|需要检查|建议检查",
    "offline_visit_advice": "就诊建议|就医建议|线下就诊|挂号建议|科室建议",
}


class HaodfQaParser(BaseParser):
    """Parser for haodf.com public QA pages."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if this page is a QA detail page (not listing)."""
        url = page.url
        if not _QA_URL_RE.search(url):
            return False
        # Exclude listing pages
        if "/list" in url:
            return False
        return True

    def parse(self, page: FetchedPage) -> ParseResult:
        """Parse a QA page into a PublicQaKnowledgeEntity."""
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # ── Question title ─────────────────────────────────────────────────
        question_title = self._extract_question_title(soup)

        # ── Question topic ─────────────────────────────────────────────────
        question_topic = self._extract_question_topic(soup, page)

        # ── Desensitized question ──────────────────────────────────────────
        desensitized_question = self._extract_question_body(soup)

        # ── Doctor's answer ────────────────────────────────────────────────
        doctor_answer = self._extract_answer(soup)

        # ── Structured advice ──────────────────────────────────────────────
        advice = self._extract_advice_sections(soup, doctor_answer)

        # ── Related diseases ───────────────────────────────────────────────
        related_diseases = self._extract_mentioned_diseases(soup, doctor_answer)

        # ── Provenance ────────────────────────────────────────────────────
        provenance = ProvenanceInfo(
            source_site="haodf.com",
            source_url=page.url,
        )

        # ── Build entity ───────────────────────────────────────────────────
        qa = PublicQaKnowledgeEntity(
            question_title=question_title or None,
            question_topic=question_topic or None,
            desensitized_question=desensitized_question or None,
            related_diseases=related_diseases,
            medical_advice=advice.get("medical_advice", []),
            medication_advice=advice.get("medication_advice", []),
            check_advice=advice.get("check_advice", []),
            offline_visit_advice=advice.get("offline_visit_advice"),
            source_site="haodf.com",
            source_url=page.url,
            field_provenance=self._build_provenance(page.url, provenance),
        )

        entity_data = qa.model_dump()
        return ParseResult(
            entity_type="public_qa_knowledge",
            entity_data=entity_data,
            warnings=warnings,
            confidence=0.85,
        )

    # ── extraction helpers ─────────────────────────────────────────────────

    def _extract_question_title(self, soup: BeautifulSoup) -> str:
        """Extract the question title from h1 or .qa-title."""
        # Try h1 first
        h1 = soup.find("h1")
        if h1:
            return clean_html(str(h1))

        # Try .qa-title
        title_el = soup.select_one(".qa-title, .question-title, .title")
        if title_el:
            return clean_html(str(title_el))

        return ""

    def _extract_question_topic(
        self, soup: BeautifulSoup, page: FetchedPage
    ) -> str:
        """Extract question topic from breadcrumb or tags."""
        # Try breadcrumb first
        breadcrumb = page.breadcrumb
        if breadcrumb:
            return " > ".join(breadcrumb)

        # Try on-page breadcrumb
        bc = extract_breadcrumb(soup)
        if bc:
            return " > ".join(bc)

        # Try tag elements
        tags_el = soup.select(".tag, .tags span, .topic, .category")
        if tags_el:
            tag_texts = [t.get_text(strip=True) for t in tags_el if t.get_text(strip=True)]
            if tag_texts:
                return "、".join(tag_texts)

        # Try metadata
        meta_topic = soup.select_one('.qa-meta span, .qa-info span')
        if meta_topic:
            return meta_topic.get_text(strip=True)

        return ""

    def _extract_question_body(self, soup: BeautifulSoup) -> str:
        """Extract the desensitized question content."""
        # Try .qa-q class
        q_el = soup.select_one(".qa-q, .question-content, .question-body, .qa-question")
        if q_el:
            return clean_html(str(q_el))

        # Try finding text between "问题描述" / "病情描述" label and the answer
        for label_text in ("问题描述", "病情描述", "患者问题", "咨询问题"):
            el = soup.find(["span", "div", "p", "strong"], string=re.compile(label_text))
            if el:
                parent = el.find_parent()
                if parent:
                    return clean_html(str(parent))

        # Try extracting text after the title but before .qa-a
        title = soup.find("h1") or soup.select_one(".qa-title")
        if title:
            parts: list[str] = []
            sibling = title.next_sibling
            answer_boundary = soup.select_one(".qa-a, .answer")
            while sibling and sibling != answer_boundary:
                if hasattr(sibling, "name") and sibling.name in ("h2", "h3"):
                    break
                text = self._element_text(sibling)
                if text:
                    parts.append(text)
                sibling = sibling.next_sibling
            if parts:
                return clean_html(" ".join(parts))

        return ""

    def _extract_answer(self, soup: BeautifulSoup) -> str:
        """Extract the doctor's answer content."""
        # Try .qa-a class
        a_el = soup.select_one(".qa-a, .answer-content, .answer-body, .doctor-answer")
        if a_el:
            return clean_html(str(a_el))

        # Try finding elements after a "医生回答" / "专家回复" label
        for label_text in ("医生回答", "专家回复", "医生回复", "回答"):
            el = soup.find(["span", "div", "p", "strong"], string=re.compile(label_text))
            if el:
                parent = el.find_parent()
                if parent:
                    return clean_html(str(parent))

        return ""

    def _extract_advice_sections(
        self, soup: BeautifulSoup, answer_text: str
    ) -> dict[str, Any]:
        """Extract structured advice from the answer.

        Returns dict with keys: medical_advice, medication_advice,
        check_advice (all list[str]), offline_visit_advice (str|None).
        """
        result: dict[str, Any] = {
            "medical_advice": [],
            "medication_advice": [],
            "check_advice": [],
            "offline_visit_advice": None,
        }

        # Look for structured sections in the answer area
        a_el = soup.select_one(".qa-a, .answer-content, .answer-body, .doctor-answer")
        search_root = a_el if a_el else soup

        for field_key, pattern in _ADVICE_SECTION_LABELS.items():
            heading = search_root.find(
                ["h2", "h3", "h4", "strong", "b", "p"],
                string=re.compile(pattern),
            )
            if heading:
                parts: list[str] = []
                sibling = heading.next_sibling
                # For next sibling, also check if heading itself is inside a p/div block
                if not sibling and heading.parent:
                    # Try looking at the next element within the parent
                    parent = heading.parent
                    idx = list(parent.children).index(heading) if heading in parent.children else -1
                    children = list(parent.children)
                    if idx >= 0 and idx + 1 < len(children):
                        sibling = children[idx + 1]

                while sibling:
                    if hasattr(sibling, "name") and sibling.name in ("h2", "h3", "h4"):
                        break
                    # Stop at next advice heading
                    stop = False
                    for _, next_pattern in _ADVICE_SECTION_LABELS.items():
                        if next_pattern == pattern:
                            continue
                        if hasattr(sibling, "string") and re.search(next_pattern, sibling.get_text(strip=True)):
                            stop = True
                            break
                    if stop:
                        break

                    text = self._element_text(sibling)
                    if text:
                        parts.append(text)
                    sibling = sibling.next_sibling

                content = "\n".join(parts).strip()
                if content:
                    if field_key == "offline_visit_advice":
                        result[field_key] = clean_html(content)
                    else:
                        result[field_key] = self._split_lines(content)

        return result

    def _extract_mentioned_diseases(
        self, soup: BeautifulSoup, answer_text: str
    ) -> list[str]:
        """Heuristically extract mentioned disease names from answer text.

        Looks for linked disease pages and Chinese disease-pattern words.
        """
        diseases: list[str] = []

        # Method 1: Linked disease pages in the answer
        a_el = soup.select_one(".qa-a, .answer-content, .answer-body, .doctor-answer")
        search_root = a_el if a_el else soup
        for a_tag in search_root.find_all("a", href=True):
            href = a_tag["href"]
            link_text = a_tag.get_text(strip=True)
            if "/citiao/jibing-" in href and link_text:
                diseases.append(link_text)

        # Method 2: Topic/tag elements
        for tag in soup.select(".qa-tags a, .tags a, .related-disease a"):
            tag_text = tag.get_text(strip=True)
            if tag_text:
                diseases.append(tag_text)

        # Deduplicate preserving order
        return list(dict.fromkeys(diseases))

    # ── utility methods ─────────────────────────────────────────────────────

    def _element_text(self, elem: Any) -> str:
        """Get text from a BeautifulSoup element safely."""
        if elem is None:
            return ""
        if hasattr(elem, "get_text"):
            return elem.get_text(strip=True)
        return str(elem).strip()

    def _split_lines(self, text: str) -> list[str]:
        """Split text into non-empty deduplicated lines."""
        if not text:
            return []
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        return list(dict.fromkeys(lines))

    def _build_provenance(
        self, url: str, base: ProvenanceInfo
    ) -> dict[str, list[ProvenanceInfo]]:
        """Build field provenance for all extracted fields."""
        fields = [
            "question_title", "question_topic", "desensitized_question",
            "medical_advice", "medication_advice", "check_advice",
            "offline_visit_advice", "related_diseases",
        ]
        return {f: [base] for f in fields}
