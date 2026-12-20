"""FTS5 + optional local multilingual vector search with Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

from typing import Any

from scholar_engine.config import TermGlossaryEntry
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import CorpusStore
from scholar_engine.db.vector import (
    DEFAULT_EMBED_MODEL,
    EmbedFn,
    has_fastembed,
    has_indexed_vectors,
    search_vectors,
)


def expand_query_with_glossary(
    query: str,
    glossary: list[TermGlossaryEntry] | None,
    *,
    max_terms: int = 12,
) -> list[str]:
    """Expand a query using multilingual term_glossary equivalents (diacritic & OpenCC aware)."""
    q_stripped = query.strip()
    if not q_stripped or not glossary:
        return []

    q_grc = normalize_text(q_stripped, "grc", for_fts=False)
    q_zh = normalize_text(q_stripped, "zh", for_fts=False)
    q_norms = {n for n in (q_grc, q_zh) if n}
    if not q_norms:
        return []

    extras: list[str] = []
    seen: set[str] = {q_stripped.lower()}

    for entry in glossary:
        candidates = [
            entry.orig,
            *entry.variants,
            entry.translit,
            *entry.en,
            *entry.zh,
        ]
        cleaned = [c.strip() for c in candidates if c and c.strip()]
        if not cleaned:
            continue

        matched = False
        for cand in cleaned:
            c_grc = normalize_text(cand, "grc", for_fts=False)
            c_zh = normalize_text(cand, "zh", for_fts=False)
            c_norms = {n for n in (c_grc, c_zh) if n}
            if c_norms & q_norms:
                matched = True
                break
            for qn in q_norms:
                for cn in c_norms:
                    if (len(cn) >= 2 and cn in qn) or (len(qn) >= 2 and " " not in qn and qn in cn):
                        matched = True
                        break
                if matched:
                    break
            if matched:
                break

        if not matched:
            continue

        for cand in cleaned:
            ck = cand.lower()
            if ck in seen:
                continue
            seen.add(ck)
            extras.append(cand)
            if len(extras) >= max_terms:
                return extras

    return extras


def rrf_fuse(
    fts_hits: list[dict[str, Any]],
    vec_hits: list[dict[str, Any]],
    *,
    k: int = 60,
    core_first: bool = True,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Deterministically fuse FTS5 and vector ranked lists using Reciprocal Rank Fusion."""
    scores: dict[str, float] = {}
    records: dict[str, dict[str, Any]] = {}

    for rank_idx, hit in enumerate(fts_hits, start=1):
        pid = hit["passage_id"]
        scores[pid] = scores.get(pid, 0.0) + 1.0 / (k + rank_idx)
        records.setdefault(pid, dict(hit))
        records[pid]["fts_rank"] = rank_idx

    for rank_idx, hit in enumerate(vec_hits, start=1):
        pid = hit["passage_id"]
        scores[pid] = scores.get(pid, 0.0) + 1.0 / (k + rank_idx)
        records.setdefault(pid, dict(hit))
        records[pid]["vec_rank"] = rank_idx
        if "vec_score" in hit:
            records[pid]["vec_score"] = hit["vec_score"]
        if "vec_backend" in hit:
            records[pid]["vec_backend"] = hit["vec_backend"]

    if core_first:
        for pid, rec in records.items():
            prio = int(rec.get("work_priority") or 100)
            scores[pid] *= 0.85 + 0.30 * (prio / 100.0)

    ranked_ids = sorted(
        scores.keys(),
        key=lambda pid: (-scores[pid], -int(records[pid].get("work_priority") or 100), pid),
    )
    fused: list[dict[str, Any]] = []
    for pid in ranked_ids[:limit]:
        rec = records[pid]
        rec["rrf_score"] = round(scores[pid], 6)
        rec["match_mode"] = "hybrid"
        fused.append(rec)
    return fused


def search_corpus(
    store: CorpusStore,
    query: str,
    *,
    mode: str = "fts",
    work_key: str | None = None,
    language: str | None = None,
    categories: list[str] | None = None,
    core_first: bool = True,
    limit: int = 10,
    embed_fn: EmbedFn | None = None,
    model_name: str = DEFAULT_EMBED_MODEL,
    glossary: list[TermGlossaryEntry] | None = None,
    expand_terms: bool = False,
) -> list[dict[str, Any]]:
    """Search passages via FTS5, vector, or Hybrid RRF (gracefully degrades to FTS5 if vec unavailable)."""
    if mode not in ("fts", "vec", "hybrid"):
        raise ValueError(f"Unsupported search mode: {mode}. Expected 'fts', 'vec', or 'hybrid'.")

    extra_queries = expand_query_with_glossary(query, glossary) if expand_terms else None

    if mode == "fts":
        hits = store.search_fts(
            query,
            extra_queries=extra_queries,
            work_key=work_key,
            language=language,
            categories=categories,
            core_first=core_first,
            limit=limit,
        )
        for h in hits:
            h["match_mode"] = "fts"
            if extra_queries:
                h["expanded_terms"] = extra_queries
        return hits

    can_run_vec = has_indexed_vectors(store) and (embed_fn is not None or has_fastembed())

    if mode == "vec":
        if not can_run_vec:
            return []
        hits = search_vectors(
            store,
            query,
            embed_fn=embed_fn,
            model_name=model_name,
            work_key=work_key,
            language=language,
            categories=categories,
            limit=limit * 2 if core_first else limit,
        )
        for h in hits:
            h["match_mode"] = "vec"
        if core_first:
            hits.sort(
                key=lambda h: (
                    -(float(h.get("vec_score", 0.0)) * (0.85 + 0.30 * (int(h.get("work_priority") or 100) / 100.0))),
                    -int(h.get("work_priority") or 100),
                    str(h.get("passage_id") or ""),
                )
            )
        return hits[:limit]

    # Hybrid RRF mode
    fts_hits = store.search_fts(
        query,
        extra_queries=extra_queries,
        work_key=work_key,
        language=language,
        categories=categories,
        core_first=core_first,
        limit=limit * 2,
    )
    if not can_run_vec:
        for h in fts_hits[:limit]:
            h["match_mode"] = "fts"
            if extra_queries:
                h["expanded_terms"] = extra_queries
        return fts_hits[:limit]

    vec_hits = search_vectors(
        store,
        query,
        embed_fn=embed_fn,
        model_name=model_name,
        work_key=work_key,
        language=language,
        categories=categories,
        limit=limit * 2,
    )
    fused = rrf_fuse(fts_hits, vec_hits, core_first=core_first, limit=limit)
    if extra_queries:
        for h in fused:
            h["expanded_terms"] = extra_queries
    return fused
