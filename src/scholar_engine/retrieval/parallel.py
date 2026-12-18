"""Parallel cross-edition passage retrieval with layered notes and deep links."""

from __future__ import annotations

from typing import Any

from scholar_engine.db.store import CorpusStore
from scholar_engine.verify.citation_formatter import format_citations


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
    """Fetch parallel passages, categorized notes, and formatted citations for a work_key + canonical anchor."""
    editions = store.fetch_anchor_passages(
        scholar_id=scholar_id,
        work_key=work_key,
        anchor=anchor,
        edition_id=edition_id,
        all_editions=all_editions,
        window=window,
    )
    for ed in editions:
        ed["citations"] = format_citations(
            scholar_id=scholar_id,
            work_key=work_key,
            anchor=ed.get("matched_anchor") or anchor,
            title_orig=ed.get("title_orig"),
            title_zh=ed.get("title_zh"),
            edition_id=ed.get("edition_id"),
            citation_scheme=ed.get("citation_scheme"),
            language=ed.get("language"),
            biblio=ed.get("biblio"),
        )
    return {
        "scholar_id": scholar_id,
        "work_key": work_key,
        "requested_anchor": anchor,
        "all_editions": all_editions,
        "window": window,
        "edition_count": len(editions),
        "citations": editions[0]["citations"] if editions else None,
        "editions": editions,
    }
