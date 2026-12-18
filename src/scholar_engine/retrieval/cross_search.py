"""Cross-scholar federated search across multiple scholars/*/corpus.db databases."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from scholar_engine.db.store import CorpusStore
from scholar_engine.retrieval.search import search_corpus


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
    limit_per_scholar: int = 5,
    total_limit: int = 20,
) -> dict[str, Any]:
    """Run federated search across multiple scholar databases and return unified hits."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    target_scholars = scholars if scholars else discover_ingested_scholars(root)

    all_hits: list[dict[str, Any]] = []
    searched: list[str] = []

    for sid in target_scholars:
        db_path = root / "scholars" / sid / "corpus.db"
        if not db_path.exists():
            continue
        searched.append(sid)
        with CorpusStore(db_path) as store:
            hits = search_corpus(
                store,
                query,
                mode=mode,
                work_key=work_key,
                language=language,
                categories=categories,
                core_first=core_first,
                limit=limit_per_scholar,
            )
            for h in hits:
                h["scholar_id"] = sid
                all_hits.append(h)

    # Sort FTS hits by BM25 rank (lower is better in SQLite FTS5) or RRF score descending
    def _sort_key(item: dict[str, Any]) -> tuple[int, float, int, str]:
        prio_tie = -int(item.get("work_priority") or 100) if core_first else 0
        if "rrf_score" in item:
            return (0, -float(item["rrf_score"]), prio_tie, str(item["passage_id"]))
        return (1, float(item.get("rank", 0.0)), prio_tie, str(item["passage_id"]))

    all_hits.sort(key=_sort_key)
    return {
        "query": query,
        "mode": mode,
        "scholars_searched": searched,
        "total_hits": len(all_hits[:total_limit]),
        "hits": all_hits[:total_limit],
    }
