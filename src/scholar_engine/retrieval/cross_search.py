"""Cross-scholar federated search across multiple scholars/*/corpus.db databases.

Uses scale-invariant cross-scholar Reciprocal Rank Fusion (RRF) so raw SQLite BM25
scores from differently sized scholar corpora are never compared directly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from scholar_engine.config import load_manifest
from scholar_engine.db.store import CorpusStore
from scholar_engine.retrieval.search import expand_query_with_glossary, search_corpus


def discover_ingested_scholars(base_dir: Path | None = None) -> list[str]:
    """Return sorted scholar_ids that currently have a corpus.db."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    scholars_root = root / "scholars"
    if not scholars_root.exists():
        return []
    found: list[str] = []
    for child in sorted(scholars_root.iterdir()):
        if child.is_dir() and not child.name.startswith("_") and (child / "corpus.db").exists():
            found.append(child.name)
    return found


def search_across_scholars(
    query: str,
    *,
    base_dir: Path | None = None,
    scholars: list[str] | None = None,
    mode: str = "fts",
    work_key: str | None = None,
    language: str | None = None,
    categories: list[str] | None = None,
    core_first: bool = True,
    expand_terms: bool = False,
    limit_per_scholar: int = 5,
    total_limit: int = 20,
    rrf_k: int = 60,
) -> dict[str, Any]:
    """Run federated search across multiple scholar databases using cross-scholar RRF."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    target_scholars = scholars or discover_ingested_scholars(root)

    all_hits: list[dict[str, Any]] = []
    searched: list[str] = []
    expanded_by_scholar: dict[str, list[str]] = {}

    for sid in target_scholars:
        db_path = root / "scholars" / sid / "corpus.db"
        if not db_path.exists():
            continue
        searched.append(sid)
        glossary = None
        if expand_terms:
            try:
                manifest = load_manifest(sid, root)
                glossary = manifest.term_glossary
                extra = expand_query_with_glossary(query, glossary)
                if extra:
                    expanded_by_scholar[sid] = extra
            except FileNotFoundError:
                glossary = None

        with CorpusStore(db_path) as store:
            hits = search_corpus(
                store,
                query,
                mode=mode,
                work_key=work_key,
                language=language,
                categories=categories,
                core_first=core_first,
                limit=max(limit_per_scholar * 2, 10),
                glossary=glossary,
                expand_terms=expand_terms,
            )
            for scholar_rank, h in enumerate(hits[:limit_per_scholar], start=1):
                base_rrf = 1.0 / (rrf_k + scholar_rank)
                prio = int(h.get("work_priority") or 100)
                weight = (0.85 + 0.30 * (prio / 100.0)) if core_first else 1.0
                h["scholar_id"] = sid
                h["scholar_rank"] = scholar_rank
                h["cross_rrf_score"] = round(base_rrf * weight, 6)
                all_hits.append(h)

    all_hits.sort(
        key=lambda item: (
            -float(item.get("cross_rrf_score", 0.0)),
            -int(item.get("work_priority") or 100) if core_first else 0,
            str(item.get("scholar_id") or ""),
            str(item.get("passage_id") or ""),
        )
    )
    limited = all_hits[:total_limit]
    return {
        "query": query,
        "mode": mode,
        "ranking_method": "cross_scholar_rrf",
        "scholars_searched": searched,
        "expanded_terms": expanded_by_scholar,
        "total_hits": len(limited),
        "hits": limited,
    }
