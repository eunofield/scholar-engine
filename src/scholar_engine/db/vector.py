"""Optional local multilingual vector indexing (sqlite-vec + fastembed) with graceful degradation.

Core CLI remains 100% functional via FTS5 when optional `vec` dependencies are not installed.
When `sqlite-vec` is installed and loadable, `passage_vec0` virtual tables (cosine distance)
and native C `vec_distance_cosine()` are used automatically; otherwise a pure-Python cosine
fallback operates directly over `passage_vectors`.
"""

from __future__ import annotations

import contextlib
import math
import sqlite3
import struct
from collections.abc import Callable
from typing import Any

from scholar_engine.db.store import CorpusStore


EmbedFn = Callable[[list[str]], list[list[float]]]
DEFAULT_EMBED_MODEL = "intfloat/multilingual-e5-small"


def has_sqlite_vec() -> bool:
    try:
        import sqlite_vec  # type: ignore[import-not-found]  # noqa: F401

        return True
    except ImportError:
        return False


def has_fastembed() -> bool:
    try:
        import fastembed  # type: ignore[import-not-found]  # noqa: F401

        return True
    except ImportError:
        return False


def _try_load_sqlite_vec(conn: sqlite3.Connection) -> bool:
    """Attempt to load sqlite-vec extension onto an open SQLite connection."""
    if not hasattr(conn, "enable_load_extension"):
        return False
    try:
        import sqlite_vec  # type: ignore[import-not-found]
    except ImportError:
        return False
    try:
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        return True
    except (AttributeError, sqlite3.OperationalError, OSError):
        return False
    finally:
        with contextlib.suppress(AttributeError, sqlite3.OperationalError):
            conn.enable_load_extension(False)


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
    store.conn.execute(
        """
        CREATE TABLE IF NOT EXISTS passage_vec_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )
    store.conn.commit()


def _has_vec0_table(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='passage_vec0'"
    ).fetchone()
    return row is not None


def _sync_vec0_table(store: CorpusStore, dim: int, model_name: str | None = None) -> bool:
    """Create or rebuild the sqlite-vec `passage_vec0` virtual table for the active embedding dimension."""
    if not _try_load_sqlite_vec(store.conn):
        return False

    dim_int = int(dim)
    if dim_int <= 0:
        return False

    meta_row = store.conn.execute(
        "SELECT value FROM passage_vec_meta WHERE key = 'dim'"
    ).fetchone()
    stored_dim = int(meta_row["value"]) if meta_row else None
    needs_rebuild = (not _has_vec0_table(store.conn)) or (stored_dim != dim_int)

    if needs_rebuild:
        try:
            store.conn.execute("DROP TABLE IF EXISTS passage_vec0")
            store.conn.execute(
                f"CREATE VIRTUAL TABLE passage_vec0 USING vec0("
                f"rowid INTEGER PRIMARY KEY, embedding float[{dim_int}] distance_metric=cosine)"
            )
            existing_rows = store.conn.execute(
                "SELECT rowid, vec_blob FROM passage_vectors WHERE dim = ?",
                (dim_int,),
            ).fetchall()
            if existing_rows:
                store.conn.executemany(
                    "INSERT INTO passage_vec0(rowid, embedding) VALUES (?, ?)",
                    [(int(r["rowid"]), r["vec_blob"]) for r in existing_rows],
                )
            store.conn.execute(
                "INSERT OR REPLACE INTO passage_vec_meta(key, value) VALUES ('dim', ?)",
                (str(dim_int),),
            )
            if model_name:
                store.conn.execute(
                    "INSERT OR REPLACE INTO passage_vec_meta(key, value) VALUES ('model_name', ?)",
                    (model_name,),
                )
            store.conn.commit()
        except sqlite3.OperationalError:
            return False
    return True


def _pack_vec(vec: list[float]) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def _unpack_vec(blob: bytes, dim: int) -> tuple[float, ...]:
    return struct.unpack(f"<{dim}f", blob)


def _cosine_sim(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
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

    dim = len(vectors[0])
    vec_loaded = _try_load_sqlite_vec(store.conn)
    if vec_loaded and _has_vec0_table(store.conn):
        old_ids = store.conn.execute(
            "SELECT rowid FROM passage_vectors WHERE work_id = ?",
            (work_id,),
        ).fetchall()
        if old_ids:
            store.conn.executemany(
                "DELETE FROM passage_vec0 WHERE rowid = ?",
                [(int(r["rowid"]),) for r in old_ids],
            )

    store.conn.execute("DELETE FROM passage_vectors WHERE work_id = ?", (work_id,))
    store.conn.executemany(
        """
        INSERT INTO passage_vectors (passage_id, work_id, model_name, dim, vec_blob)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (r["passage_id"], work_id, model_name, len(v), _pack_vec(v))
            for r, v in zip(rows, vectors, strict=True)
        ],
    )
    store.conn.commit()

    if vec_loaded and _sync_vec0_table(store, dim, model_name=model_name):
        new_rows = store.conn.execute(
            "SELECT rowid, vec_blob FROM passage_vectors WHERE work_id = ? AND dim = ?",
            (work_id, dim),
        ).fetchall()
        if new_rows:
            store.conn.executemany(
                "INSERT OR REPLACE INTO passage_vec0(rowid, embedding) VALUES (?, ?)",
                [(int(r["rowid"]), r["vec_blob"]) for r in new_rows],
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


def _row_to_vec_hit(row: sqlite3.Row, vec_score: float, backend: str) -> dict[str, Any]:
    return {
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
        "vec_score": round(vec_score, 6),
        "vec_backend": backend,
    }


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
    """Run cosine-similarity vector retrieval (sqlite-vec accelerated when available, else Python)."""
    if not has_indexed_vectors(store):
        return []

    fn = embed_fn or build_default_embedder(model_name)
    q_vec = fn([query])[0]
    q_blob = _pack_vec(q_vec)
    q_dim = len(q_vec)
    has_filters = bool(work_key or language or categories)

    if _try_load_sqlite_vec(store.conn):
        try:
            if not has_filters and _has_vec0_table(store.conn):
                sql_knn = """
                    WITH knn AS (
                        SELECT rowid, distance
                        FROM passage_vec0
                        WHERE embedding MATCH ? AND k = ?
                    )
                    SELECT
                        v.passage_id,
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
                        ) AS locator_uri,
                        knn.distance
                    FROM knn
                    JOIN passage_vectors v ON v.rowid = knn.rowid
                    JOIN passages p ON v.passage_id = p.passage_id
                    JOIN works w ON p.work_id = w.work_id
                    ORDER BY knn.distance, v.passage_id
                """
                rows = store.conn.execute(sql_knn, (q_blob, max(1, int(limit)))).fetchall()
                return [
                    _row_to_vec_hit(row, 1.0 - float(row["distance"]), "sqlite_vec_knn")
                    for row in rows
                ]

            sql_cos = """
                SELECT
                    v.passage_id,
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
                    ) AS locator_uri,
                    vec_distance_cosine(v.vec_blob, ?) AS distance
                FROM passage_vectors v
                JOIN passages p ON v.passage_id = p.passage_id
                JOIN works w ON p.work_id = w.work_id
                WHERE v.dim = ?
            """
            params_cos: list[Any] = [q_blob, q_dim]
            if work_key:
                sql_cos += " AND w.work_key = ?"
                params_cos.append(work_key)
            if language:
                sql_cos += " AND w.language = ?"
                params_cos.append(language)
            if categories:
                cat_ph = ",".join("?" for _ in categories)
                sql_cos += f" AND w.work_category IN ({cat_ph})"
                params_cos.extend(categories)
            sql_cos += " ORDER BY distance, v.passage_id LIMIT ?"
            params_cos.append(max(1, int(limit)))
            rows = store.conn.execute(sql_cos, params_cos).fetchall()
            return [
                _row_to_vec_hit(row, 1.0 - float(row["distance"]), "sqlite_vec_cosine")
                for row in rows
            ]
        except sqlite3.OperationalError:
            pass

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
        scored.append((sim, _row_to_vec_hit(row, sim, "python_cosine")))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["passage_id"]))
    return [item for _, item in scored[:limit]]
