"""URL deduplication with canonicalization.

Strips tracking params (utm, spm, from, ref, etc.) and normalizes URLs
before checking for duplicates. Uses in-memory set for speed.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode


# Tracking query params to strip
_TRACKING_KEYS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "spm", "from", "ref", "source", "track", "r", "_ga", "_gl", "gclid",
    "fbclid", "msclkid",
}

# URL fragments that end with these are collapsed: trailing /, /#, #, ?
_TAIL_CLEAN = re.compile(r"[/#?]$")

# Ignore www. prefix in host normalization
_WWW_PREFIX = re.compile(r"^www\.", re.IGNORECASE)


class UrlDedup:
    """URL deduplication set with canonicalization."""

    def __init__(self):
        self._seen: set[str] = set()

    def canonicalize(self, url: str) -> str:
        """Normalize a URL: lowercase host, strip tracking params, remove fragment,
        normalize trailing slash, and strip common noise."""
        try:
            parsed = urlparse(url)
        except Exception:
            return url

        # Lowercase host, strip www prefix and port if default
        host = _WWW_PREFIX.sub("", parsed.netloc).lower()
        if host.endswith(":80") and parsed.scheme == "http":
            host = host[:-3]
        if host.endswith(":443") and parsed.scheme == "https":
            host = host[:-4]

        # Lowercase scheme
        scheme = parsed.scheme.lower()

        # Normalize path: trailing slash removal (except root)
        path = parsed.path
        if path != "/":
            path = _TAIL_CLEAN.sub("", path)

        # Strip tracking query params
        if parsed.query:
            qs = parse_qs(parsed.query, keep_blank_values=False)
            cleaned = {k: v for k, v in qs.items() if k.lower() not in _TRACKING_KEYS}
            query = urlencode(cleaned, doseq=True)
        else:
            query = ""

        # Drop fragment entirely
        return urlunparse((scheme, host, path, parsed.params, query, ""))

    def is_new(self, url: str) -> bool:
        """Check if URL has not been seen, and mark it as seen if new."""
        canonical = self.canonicalize(url)
        if canonical in self._seen:
            return False
        self._seen.add(canonical)
        return True

    def mark_seen(self, url: str) -> None:
        """Force mark a URL as seen without checking (e.g., during resume)."""
        canonical = self.canonicalize(url)
        self._seen.add(canonical)

    def __contains__(self, url: str) -> bool:
        return self.canonicalize(url) in self._seen

    def __len__(self) -> int:
        return len(self._seen)

    def persist(self, path: Path) -> None:
        """Save seen URLs to a JSONL file for checkpoint."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for url in sorted(self._seen):
                f.write(url + "\n")

    @classmethod
    def restore(cls, path: Path) -> "UrlDedup":
        """Load seen URLs from a checkpoint file."""
        dedup = cls()
        if not path.exists():
            return dedup
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    dedup._seen.add(line)
        return dedup
