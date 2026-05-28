"""Entity-level deduplication — within-site name + alias matching.

Uses normalized name lookup to detect duplicate entities.
"""

from __future__ import annotations

from loguru import logger

from core.extractor.entity_normalizer import make_lookup_key


class EntityDedup:
    """Within-site entity deduplication using name + alias lookup keys.

    Stores seen entity names (and aliases) in memory.
    Checks new entities against known names.
    """

    def __init__(self):
        self._seen_keys: set[str] = set()
        self._duplicate_count: int = 0

    def is_new(self, name: str, aliases: list[str] | None = None) -> bool:
        """Check if an entity with this name or aliases has been seen.

        If new, the name (and aliases) are added to the seen set.
        """
        keys = [make_lookup_key(name)]
        if aliases:
            keys.extend(make_lookup_key(a) for a in aliases)

        for key in keys:
            if not key:
                continue
            if key in self._seen_keys:
                self._duplicate_count += 1
                logger.debug(f"[dedup] duplicate entity: {name} (key={key})")
                return False

        # All keys are new — register them
        for key in keys:
            if key:
                self._seen_keys.add(key)
        return True

    def mark_seen(self, name: str, aliases: list[str] | None = None) -> None:
        """Force register an entity name without checking."""
        keys = [make_lookup_key(name)]
        if aliases:
            keys.extend(make_lookup_key(a) for a in aliases)
        for key in keys:
            if key:
                self._seen_keys.add(key)

    @property
    def size(self) -> int:
        return len(self._seen_keys)

    @property
    def duplicates(self) -> int:
        return self._duplicate_count
