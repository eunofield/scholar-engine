"""SQLite Canonical Corpus IR storage, FTS5 indexing, and query primitives."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from scholar_engine.db.normalize import normalize_anchor, normalize_text


SCHEMA_PATH = Path(__file__).with_name("schema.sql")


@dataclass(slots=True)
class WorkRecord:
    work_id: str
    scholar_id: str
    work_key: str
    title_orig: str
    title_zh: str | None
    edition_id: str
    edition_tier: str
    language: str
    citation_scheme: str
    source_type: str
    source_uri: str | None = None
    zotero_item_key: str | None = None
    work_category: str = "core_treatise"
    work_priority: int = 100
    biblio_json: str | None = None


@dataclass(slots=True)
class TocNodeRecord:
    node_id: str
    work_id: str
    parent_id: str | None
    level: int
    seq_num: int
    title: str
    start_anchor: str | None = None
    end_anchor: str | None = None
    page_start: int | None = None
    page_end: int | None = None


@dataclass(slots=True)
class PassageRecord:
    passage_id: str
    work_id: str
    toc_node_id: str | None
    seq_num: int
    canonical_anchor: str | None
    local_locator: str
    page_num: int | None
    text_raw: str
    text_norm: str
    char_count: int


@dataclass(slots=True)
class NoteRecord:
    note_id: str
    work_id: str
    passage_id: str | None
    note_marker: str | None
    note_layer: str
    canonical_anchor: str | None
    page_num: int | None
    text_raw: str
    text_norm: str


class CorpusStore:
    """Thin, deterministic SQLite store for a single scholar's corpus.db."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.init_schema()

    def init_schema(self) -> None:
        ddl = SCHEMA_PATH.read_text(encoding="utf-8")
        self.conn.executescript(ddl)
        self._migrate_schema()
        self.conn.commit()

    def _migrate_schema(self) -> None:
        """Apply lossless additive migrations for pre-v2.2 SQLite databases."""
        cols = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(works)").fetchall()
        }
        if "work_category" not in cols:
            self.conn.execute(
                "ALTER TABLE works ADD COLUMN work_category TEXT NOT NULL DEFAULT 'core_treatise'"
            )
        if "work_priority" not in cols:
            self.conn.execute(
                "ALTER TABLE works ADD COLUMN work_priority INTEGER NOT NULL DEFAULT 100"
            )
        if "biblio_json" not in cols:
            self.conn.execute("ALTER TABLE works ADD COLUMN biblio_json TEXT")

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def upsert_work_bundle(
        self,
        work: WorkRecord,
        toc_nodes: list[TocNodeRecord],
        passages: list[PassageRecord],
        notes: list[NoteRecord],
        *,
        fallback_section_granularity: bool = False,
    ) -> dict[str, Any]:
        """Atomically replace a work's rows, FTS5 entries, and anchor_map."""
        cur = self.conn.cursor()
        try:
            cur.execute("BEGIN")
            # Clear prior FTS entries for this work_id before cascade delete
            cur.execute("DELETE FROM passages_fts WHERE work_id = ?", (work.work_id,))
            cur.execute("DELETE FROM notes_fts WHERE work_id = ?", (work.work_id,))
            cur.execute("DELETE FROM works WHERE work_id = ?", (work.work_id,))

            cur.execute(
                """
                INSERT INTO works (
                    work_id, scholar_id, work_key, title_orig, title_zh,
                    edition_id, edition_tier, language, citation_scheme,
                    source_type, source_uri, zotero_item_key,
                    work_category, work_priority, biblio_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    work.work_id,
                    work.scholar_id,
                    work.work_key,
                    work.title_orig,
                    work.title_zh,
                    work.edition_id,
                    work.edition_tier,
                    work.language,
                    work.citation_scheme,
                    work.source_type,
                    work.source_uri,
                    work.zotero_item_key,
                    work.work_category,
                    int(work.work_priority),
                    work.biblio_json,
                ),
            )

            cur.executemany(
                """
                INSERT INTO toc_nodes (
                    node_id, work_id, parent_id, level, seq_num,
                    title, start_anchor, end_anchor, page_start, page_end
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        n.node_id,
                        n.work_id,
                        n.parent_id,
                        n.level,
                        n.seq_num,
                        n.title,
                        n.start_anchor,
                        n.end_anchor,
                        n.page_start,
                        n.page_end,
                    )
                    for n in toc_nodes
                ],
            )

            cur.executemany(
                """
                INSERT INTO passages (
                    passage_id, work_id, toc_node_id, seq_num, canonical_anchor,
                    local_locator, page_num, text_raw, text_norm, char_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        p.passage_id,
                        p.work_id,
                        p.toc_node_id,
                        p.seq_num,
                        p.canonical_anchor,
                        p.local_locator,
                        p.page_num,
                        p.text_raw,
                        p.text_norm,
                        p.char_count,
                    )
                    for p in passages
                ],
            )

            cur.executemany(
                """
                INSERT INTO passages_fts (passage_id, work_id, canonical_anchor, text_raw, text_norm)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (p.passage_id, p.work_id, p.canonical_anchor or "", p.text_raw, p.text_norm)
                    for p in passages
                ],
            )

            cur.executemany(
                """
                INSERT INTO notes (
                    note_id, work_id, passage_id, note_marker, note_layer,
                    canonical_anchor, page_num, text_raw, text_norm
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        nt.note_id,
                        nt.work_id,
                        nt.passage_id,
                        nt.note_marker,
                        nt.note_layer,
                        nt.canonical_anchor,
                        nt.page_num,
                        nt.text_raw,
                        nt.text_norm,
                    )
                    for nt in notes
                ],
            )

            cur.executemany(
                """
                INSERT INTO notes_fts (note_id, work_id, note_layer, text_raw, text_norm)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (nt.note_id, nt.work_id, nt.note_layer, nt.text_raw, nt.text_norm)
                    for nt in notes
                ],
            )

            anchor_rows: list[tuple[Any, ...]] = []
            anchored_count = 0
            for p in passages:
                if not p.canonical_anchor:
                    continue
                anchored_count += 1
                _, norm_keys = normalize_anchor(
                    p.canonical_anchor,
                    fallback_section_granularity=fallback_section_granularity,
                )
                locator_uri = self._build_locator_uri(work, p)
                for key in norm_keys:
                    anchor_rows.append(
                        (
                            work.scholar_id,
                            work.work_key,
                            p.canonical_anchor,
                            key,
                            work.edition_id,
                            p.passage_id,
                            locator_uri,
                        )
                    )

            cur.executemany(
                """
                INSERT INTO anchor_map (
                    scholar_id, work_key, canonical_anchor, anchor_norm,
                    edition_id, passage_id, locator_uri
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                anchor_rows,
            )

            self.conn.commit()
            coverage = (anchored_count / len(passages)) if passages else 0.0
            return {
                "work_id": work.work_id,
                "passage_count": len(passages),
                "note_count": len(notes),
                "toc_count": len(toc_nodes),
                "anchor_coverage": round(coverage, 4),
            }
        except Exception:
            self.conn.rollback()
            raise

    @staticmethod
    def _build_locator_uri(work: WorkRecord, passage: PassageRecord) -> str | None:
        if work.zotero_item_key and passage.page_num is not None:
            return f"zotero://open-pdf/library/items/{work.zotero_item_key}?page={passage.page_num}"
        if work.zotero_item_key:
            return f"zotero://select/library/items/{work.zotero_item_key}"
        if work.source_uri:
            return f"{work.source_uri}#{passage.local_locator}"
        return passage.local_locator

    def record_ingest_run(
        self,
        scholar_id: str,
        work_id: str,
        status: str,
        passage_count: int,
        note_count: int,
        anchor_coverage: float,
        warnings: list[str] | None = None,
    ) -> str:
        run_id = uuid.uuid4().hex[:12]
        self.conn.execute(
            """
            INSERT INTO ingest_runs (
                run_id, scholar_id, work_id, status, passage_count,
                note_count, anchor_coverage, warnings_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                scholar_id,
                work_id,
                status,
                passage_count,
                note_count,
                anchor_coverage,
                json.dumps(warnings or [], ensure_ascii=False),
            ),
        )
        self.conn.commit()
        return run_id

    def list_works(self, work_key: str | None = None) -> list[dict[str, Any]]:
        if work_key:
            rows = self.conn.execute(
                "SELECT * FROM works WHERE work_key = ? ORDER BY work_id", (work_key,)
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM works ORDER BY work_key, work_id").fetchall()
        return [dict(r) for r in rows]

    def get_toc(self, work_key: str | None = None, max_depth: int | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT t.*, w.work_key, w.edition_id, w.title_orig, w.title_zh
            FROM toc_nodes t
            JOIN works w ON t.work_id = w.work_id
            WHERE 1=1
        """
        params: list[Any] = []
        if work_key:
            sql += " AND w.work_key = ?"
            params.append(work_key)
        if max_depth is not None:
            sql += " AND t.level <= ?"
            params.append(max_depth)
        sql += " ORDER BY w.work_key, w.edition_id, t.seq_num"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    @staticmethod
    def _build_fts_subquery(query_str: str, language: str | None) -> str:
        """Build a dual-column FTS5 match subquery over text_norm and text_raw for one term."""
        q_stripped = query_str.strip()
        if not q_stripped:
            return ""

        norm_variants: list[str] = []
        if any("\u4e00" <= c <= "\u9fff" for c in q_stripped):
            norm_q = normalize_text(q_stripped, "zh", for_fts=True)
        elif any("\u0370" <= c <= "\u03ff" or "\u1f00" <= c <= "\u1fff" for c in q_stripped):
            norm_q = normalize_text(q_stripped, "grc", for_fts=True)
        else:
            norm_q = normalize_text(q_stripped, language or "en", for_fts=True)

        raw_escaped = q_stripped.replace('"', '""')
        norm_tokens = [tok.replace('"', '""') for tok in norm_q.split() if tok]
        if norm_tokens:
            norm_expr = " AND ".join(f'"{t}"' for t in norm_tokens)
            norm_variants.append(f"(text_norm : ({norm_expr}))")
        norm_variants.append(f'(text_raw : "{raw_escaped}")')
        return " OR ".join(norm_variants)

    def search_fts(
        self,
        query: str,
        *,
        extra_queries: list[str] | None = None,
        work_key: str | None = None,
        language: str | None = None,
        categories: list[str] | None = None,
        core_first: bool = True,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Dual-column FTS5 search over text_raw and language-normalized text_norm."""
        subqueries: list[str] = []
        seen_terms: set[str] = set()
        for term in [query, *(extra_queries or [])]:
            t_clean = term.strip()
            t_key = t_clean.lower()
            if not t_clean or t_key in seen_terms:
                continue
            seen_terms.add(t_key)
            sub = self._build_fts_subquery(t_clean, language)
            if sub:
                subqueries.append(f"({sub})")
        if not subqueries:
            return []
        fts_query = " OR ".join(subqueries)

        sql = """
            SELECT
                p.passage_id,
                p.work_id,
                w.work_key,
                w.edition_id,
                w.edition_tier,
                w.language,
                w.citation_scheme,
                w.title_orig,
                w.title_zh,
                w.work_category,
                w.work_priority,
                p.canonical_anchor,
                p.local_locator,
                p.page_num,
                p.text_raw,
                bm25(passages_fts) AS rank,
                (
                    SELECT a.locator_uri FROM anchor_map a
                    WHERE a.passage_id = p.passage_id
                    LIMIT 1
                ) AS locator_uri
            FROM passages_fts
            JOIN passages p ON passages_fts.passage_id = p.passage_id
            JOIN works w ON p.work_id = w.work_id
            WHERE passages_fts MATCH ?
        """
        params: list[Any] = [fts_query]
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

        fetch_limit = max(limit * 3, 30) if core_first else limit
        sql += " ORDER BY rank LIMIT ?"
        params.append(fetch_limit)
        try:
            rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        except sqlite3.OperationalError:
            return []

        if not core_first:
            return rows[:limit]

        for row in rows:
            raw_rank = float(row.get("rank", 0.0))
            prio = int(row.get("work_priority") or 100)
            row["raw_rank"] = raw_rank
            weight = 0.85 + 0.30 * (prio / 100.0)
            adj = raw_rank * weight if raw_rank < 0 else raw_rank - 0.001 * prio
            row["rank"] = round(adj, 6)

        rows.sort(
            key=lambda r: (
                float(r.get("rank", 0.0)),
                -int(r.get("work_priority") or 100),
                str(r.get("passage_id") or ""),
            )
        )
        return rows[:limit]

    def fetch_anchor_passages(
        self,
        scholar_id: str,
        work_key: str,
        anchor: str,
        *,
        edition_id: str | None = None,
        all_editions: bool = False,
        window: int = 0,
    ) -> list[dict[str, Any]]:
        """Fetch passages for a canonical anchor across one or all editions, with optional ±window."""
        _, fallback_keys = normalize_anchor(anchor, fallback_section_granularity=True)
        if not fallback_keys:
            return []

        placeholders = ",".join("?" for _ in fallback_keys)
        sql = f"""
            SELECT DISTINCT
                a.edition_id,
                a.passage_id,
                a.canonical_anchor,
                a.locator_uri,
                w.work_id,
                w.edition_tier,
                w.language,
                w.citation_scheme,
                w.work_category,
                w.work_priority,
                w.biblio_json,
                w.title_orig,
                w.title_zh,
                p.seq_num
            FROM anchor_map a
            JOIN passages p ON a.passage_id = p.passage_id
            JOIN works w ON p.work_id = w.work_id
            WHERE a.scholar_id = ?
              AND a.work_key = ?
              AND a.anchor_norm IN ({placeholders})
        """
        params: list[Any] = [scholar_id, work_key, *fallback_keys]
        if edition_id and not all_editions:
            sql += " AND a.edition_id = ?"
            params.append(edition_id)
        sql += " ORDER BY w.edition_tier, a.edition_id, p.seq_num"

        matches = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        if not matches:
            return []

        # Group by edition_id
        by_edition: dict[str, list[dict[str, Any]]] = {}
        for m in matches:
            by_edition.setdefault(m["edition_id"], []).append(m)

        if not all_editions and not edition_id:
            first_ed = next(iter(by_edition))
            by_edition = {first_ed: by_edition[first_ed]}

        results: list[dict[str, Any]] = []
        for ed_id, ed_matches in by_edition.items():
            work_id = ed_matches[0]["work_id"]
            min_seq = min(m["seq_num"] for m in ed_matches) - max(0, window)
            max_seq = max(m["seq_num"] for m in ed_matches) + max(0, window)

            p_rows = [
                dict(r)
                for r in self.conn.execute(
                    """
                    SELECT * FROM passages
                    WHERE work_id = ? AND seq_num BETWEEN ? AND ?
                    ORDER BY seq_num
                    """,
                    (work_id, min_seq, max_seq),
                ).fetchall()
            ]
            p_ids = [p["passage_id"] for p in p_rows]
            notes_by_layer: dict[str, list[dict[str, Any]]] = {
                "authorial": [],
                "apparatus": [],
                "editorial": [],
                "translator": [],
            }
            if p_ids:
                p_ph = ",".join("?" for _ in p_ids)
                n_rows = self.conn.execute(
                    f"SELECT * FROM notes WHERE passage_id IN ({p_ph}) ORDER BY note_id",
                    p_ids,
                ).fetchall()
                for nr in n_rows:
                    nd = dict(nr)
                    notes_by_layer.setdefault(nd["note_layer"], []).append(nd)

            raw_biblio = ed_matches[0].get("biblio_json")
            biblio_obj: dict[str, Any] | None = None
            if raw_biblio:
                try:
                    parsed_b = json.loads(raw_biblio)
                    if isinstance(parsed_b, dict):
                        biblio_obj = parsed_b
                except (json.JSONDecodeError, TypeError):
                    biblio_obj = None

            results.append(
                {
                    "work_id": work_id,
                    "work_key": work_key,
                    "edition_id": ed_id,
                    "edition_tier": ed_matches[0]["edition_tier"],
                    "language": ed_matches[0]["language"],
                    "citation_scheme": ed_matches[0]["citation_scheme"],
                    "work_category": ed_matches[0]["work_category"],
                    "work_priority": ed_matches[0]["work_priority"],
                    "biblio": biblio_obj,
                    "title_orig": ed_matches[0]["title_orig"],
                    "title_zh": ed_matches[0]["title_zh"],
                    "matched_anchor": ed_matches[0]["canonical_anchor"],
                    "locator_uri": ed_matches[0]["locator_uri"],
                    "passages": p_rows,
                    "notes": notes_by_layer,
                }
            )
        return results
