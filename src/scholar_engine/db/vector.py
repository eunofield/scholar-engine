"""Optional local multilingual vector indexing (sqlite-vec + fastembed) with graceful degradation.

Core CLI remains 100% functional via FTS5 when optional `vec` dependencies are not installed.
"""

from __future__ import annotations

import math
import struct
from typing import Any, Callable

from scholar_engine.db.store import CorpusStore


EmbedFn = Callable[[list[str]], list[list[float]]]
DEFAULT_EMBED_MODEL = "intfloat/multilingual-e5-small"


def has_sqlite_vec() -> bool:
    try:
        import sqlite_vec  # type: ignore[import-not-found]  # noqa: F401

        return True
    except Exception:
        return False


def has_fastembed() -> bool:
    try:
        import fastembed  # type: ignore[import-not-found]  # noqa: F401

        return True
    except Exception:
        return False


def build_default_embedder(model_name: str = DEFAULT_EMBED_MODEL) -> EmbedFn:
    """Create a local ONNX multilingual embedder via fastembed (Apple Silicon & Linux)."""
    try:
        from fastembed import TextEmbedding  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Optional `vec` dependencies are not installed. Install with `uv sync --extra vec`."
        ) from exc

    model = TextEmbedding(model_name=model_name)

    def _embed(texts: list[str]) -> list[list[float]]:
        return [vec.tolist() for vec in model.embed(texts)]

    return _embed


def _ensure_vector_table(store: CorpusStore) -> None:
    store.conn.execute(
        """
        CREATE TABLE IF NOT EXISTS passage_vectors (
            passage_id TEXT PRIMARY KEY REFERENCES passages(passage_id) ON DELETE CASCADE,
            work_id TEXT NOT NULL,
            model_name TEXT NOT NULL,
            dim INTEGER NOT NULL,
            vec_blob BLOB NOT NULL
        )
        """
    )
    store.conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_passage_vectors_work ON passage_vectors(work_id)"
    )
    store.conn.commit()


def _pack_vec(vec: list[float]) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def _unpack_vec(blob: bytes, dim: int) -> tuple[float, ...]:
    return struct.unpack(f"<{dim}f", blob)


def _cosine_sim(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def index_work_vectors(
    store: CorpusStore,
    work_id: str,
    *,
    embed_fn: EmbedFn | None = None,
    model_name: str = DEFAULT_EMBED_MODEL,
) -> int:
    """Compute and persist passage embeddings for a work_id in corpus.db."""
    _ensure_vector_table(store)
    fn = embed_fn or build_default_embedder(model_name)

    rows = store.conn.execute(
        "SELECT passage_id, text_raw FROM passages WHERE work_id = ? ORDER BY seq_num",
        (work_id,),
    ).fetchall()
    if not rows:
        return 0

    texts = [r["text_raw"] for r in rows]
    vectors = fn(texts)
    if len(vectors) != len(rows):
        raise ValueError("Embedder returned mismatched vector count.")

    store.conn.execute("DELETE FROM passage_vectors WHERE work_id = ?", (work_id,))
    store.conn.executemany(
        """
        INSERT INTO passage_vectors (passage_id, work_id, model_name, dim, vec_blob)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (r["passage_id"], work_id, model_name, len(v), _pack_vec(v))
            for r, v in zip(rows, vectors)
        ],
    )
    store.conn.commit()
    return len(rows)


def has_indexed_vectors(store: CorpusStore) -> bool:
    row = store.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='passage_vectors'"
    ).fetchone()
    if not row:
        return False
    cnt = store.conn.execute("SELECT COUNT(*) FROM passage_vectors").fetchone()[0]
    return int(cnt) > 0


def search_vectors(
    store: CorpusStore,
    query: str,
    *,
    embed_fn: EmbedFn | None = None,
    model_name: str = DEFAULT_EMBED_MODEL,
    work_key: str | None = None,
    language: str | None = None,
    categories: list[str] | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Run cosine-similarity vector retrieval over passage_vectors."""
    if not has_indexed_vectors(store):
        return []

    fn = embed_fn or build_default_embedder(model_name)
    q_vec = fn([query])[0]

    sql = """
        SELECT
            v.passage_id,
            v.dim,
            v.vec_blob,
            p.work_id,
            w.work_key,
            w.edition_id,
            w.edition_tier,
            w.language,
            w.work_category,
            w.work_priority,
            p.canonical_anchor,
            p.local_locator,
            p.page_num,
            p.text_raw,
            (
                SELECT a.locator_uri FROM anchor_map a
                WHERE a.passage_id = p.passage_id
                LIMIT 1
            ) AS locator_uri
        FROM passage_vectors v
        JOIN passages p ON v.passage_id = p.passage_id
        JOIN works w ON p.work_id = w.work_id
        WHERE 1=1
    """
    params: list[Any] = []
    if work_key:
        sql += " AND w.work_key = ?"
        params.append(work_key)
    if language:
        sql += " AND w.language = ?"
        params.append(language)
    if categories:
        cat_ph = ",".join("?" for _ in categories)
        sql += f" AND w.work_category IN ({cat_ph})"
        params.extend(categories)

    scored: list[tuple[float, dict[str, Any]]] = []
    for row in store.conn.execute(sql, params).fetchall():
        vec = _unpack_vec(row["vec_blob"], int(row["dim"]))
        sim = _cosine_sim(q_vec, vec)
        item = {
            "passage_id": row["passage_id"],
            "work_id": row["work_id"],
            "work_key": row["work_key"],
            "edition_id": row["edition_id"],
            "edition_tier": row["edition_tier"],
            "language": row["language"],
            "work_category": row["work_category"],
            "work_priority": row["work_priority"],
            "canonical_anchor": row["canonical_anchor"],
            "local_locator": row["local_locator"],
            "page_num": row["page_num"],
            "text_raw": row["text_raw"],
            "locator_uri": row["locator_uri"],
            "vec_score": round(sim, 6),
        }
        scored.append((sim, item))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["passage_id"]))
    return [item for _, item in scored[:limit]]
