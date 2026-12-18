"""Parallel cross-edition passage retrieval with layered notes and deep links."""

from __future__ import annotations

from typing import Any

from scholar_engine.db.store import CorpusStore


def fetch_parallel(
    store: CorpusStore,
    scholar_id: str,
    work_key: str,
    anchor: str,
    *,
    edition_id: str | None = None,
    all_editions: bool = False,
    window: int = 0,
) -> dict[str, Any]:
    """Fetch parallel passages and categorized notes for a work_key + canonical anchor."""
    editions = store.fetch_anchor_passages(
        scholar_id=scholar_id,
        work_key=work_key,
        anchor=anchor,
        edition_id=edition_id,
        all_editions=all_editions,
        window=window,
    )
    return {
        "scholar_id": scholar_id,
        "work_key": work_key,
        "requested_anchor": anchor,
        "all_editions": all_editions,
        "window": window,
        "edition_count": len(editions),
        "editions": editions,
    }
