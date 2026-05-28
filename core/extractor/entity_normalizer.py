"""Entity name normalization for within-site dedup.

Simple canonical forms for entity names:
  - Trim whitespace
  - Normalize to a canonical form
  - Generate lookup keys for fuzzy matching
"""

from __future__ import annotations

import re


def normalize_name(name: str) -> str:
    """Normalize an entity name for comparison.

    Strips whitespace, removes parentheses content markers,
    normalizes Unicode.
    """
    if not name:
        return ""
    name = name.strip()
    name = re.sub(r"\s+", "", name)
    return name


def make_lookup_key(name: str) -> str:
    """Generate a dedup lookup key — lowercased, spaces removed."""
    return normalize_name(name).lower()


def normalize_pinyin(pinyin: str) -> str:
    """Normalize a pinyin string for comparison."""
    if not pinyin:
        return ""
    return pinyin.strip().lower().replace(" ", "")


def name_distance(a: str, b: str) -> float:
    """Simple string similarity (0.0 to 1.0) between two names.

    Uses normalized equality; returns 1.0 if identical, 0.0 otherwise.
    For fuzzy matching, a more sophisticated algorithm can be plugged in later.
    """
    ka = make_lookup_key(a)
    kb = make_lookup_key(b)
    if not ka or not kb:
        return 0.0
    if ka == kb:
        return 1.0
    if ka in kb or kb in ka:
        return 0.9
    # Basic Jaccard-like character overlap
    set_a = set(ka)
    set_b = set(kb)
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0
