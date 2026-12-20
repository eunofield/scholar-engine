"""Multi-adapter ingestion pipeline into SQLite IR and deterministic ToC JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from scholar_engine.adapters.base import BaseAdapter
from scholar_engine.adapters.kanripo import KanripoAdapter
from scholar_engine.adapters.markdown_raw import MarkdownRawAdapter
from scholar_engine.adapters.mineru_pdf import MineruPdfAdapter
from scholar_engine.adapters.tei_xml import TeiXmlAdapter
from scholar_engine.adapters.zotero import ZoteroAdapter
from scholar_engine.config import load_manifest, resolve_scholar_dir
from scholar_engine.db.store import CorpusStore


ADAPTER_REGISTRY: dict[str, BaseAdapter] = {
    "tei_xml": TeiXmlAdapter(),
    "markdown_raw": MarkdownRawAdapter(),
    "markdown": MarkdownRawAdapter(),
    "mineru_pdf": MineruPdfAdapter(),
    "kanripo": KanripoAdapter(),
    "zotero": ZoteroAdapter(),
}


def _safe_filename(work_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", work_id)


def ingest_scholar(
    scholar_id: str,
    base_dir: Path | None = None,
    *,
    work_key: str | None = None,
    with_vec: bool = False,
) -> dict[str, Any]:
    """Ingest all (or filtered) sources declared in scholars/{scholar_id}/manifest.yaml."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    scholar_dir = resolve_scholar_dir(scholar_id, root)
    manifest = load_manifest(scholar_id, root)

    toc_dir = scholar_dir / "toc"
    toc_dir.mkdir(parents=True, exist_ok=True)
    db_path = scholar_dir / "corpus.db"

    selected_sources = [
        s for s in manifest.sources if (work_key is None or s.work_key == work_key)
    ]

    ingested: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    with CorpusStore(db_path) as store:
        for src in selected_sources:
            adapter = ADAPTER_REGISTRY.get(src.adapter)
            if adapter is None:
                skipped.append(
                    {
                        "work_id": src.work_id,
                        "adapter": src.adapter,
                        "reason": f"Adapter '{src.adapter}' not available in current milestone.",
                    }
                )
                continue

            try:
                bundle = adapter.parse(src, manifest, scholar_dir)
            except FileNotFoundError as exc:
                skipped.append(
                    {
                        "work_id": src.work_id,
                        "adapter": src.adapter,
                        "reason": str(exc),
                    }
                )
                continue

            stats = store.upsert_work_bundle(
                bundle.work,
                bundle.toc_nodes,
                bundle.passages,
                bundle.notes,
                fallback_section_granularity=manifest.citation_config.fallback_section_granularity,
            )

            # Write deterministic ToC JSON (zero LLM cost)
            toc_payload = {
                "work_id": bundle.work.work_id,
                "work_key": bundle.work.work_key,
                "edition_id": bundle.work.edition_id,
                "title_orig": bundle.work.title_orig,
                "title_zh": bundle.work.title_zh,
                "nodes": [
                    {
                        "node_id": n.node_id,
                        "parent_id": n.parent_id,
                        "level": n.level,
                        "seq_num": n.seq_num,
                        "title": n.title,
                        "start_anchor": n.start_anchor,
                        "end_anchor": n.end_anchor,
                        "page_start": n.page_start,
                        "page_end": n.page_end,
                    }
                    for n in bundle.toc_nodes
                ],
            }
            toc_file = toc_dir / f"{_safe_filename(bundle.work.work_id)}.json"
            toc_file.write_text(
                json.dumps(toc_payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            status = "warned" if bundle.warnings else "passed"
            store.record_ingest_run(
                scholar_id=manifest.scholar_id,
                work_id=bundle.work.work_id,
                status=status,
                passage_count=stats["passage_count"],
                note_count=stats["note_count"],
                anchor_coverage=stats["anchor_coverage"],
                warnings=bundle.warnings,
            )
            stats["toc_json"] = str(toc_file)
            stats["warnings"] = bundle.warnings
            if with_vec:
                try:
                    from scholar_engine.db.vector import index_work_vectors

                    stats["vector_count"] = index_work_vectors(store, bundle.work.work_id)
                except (RuntimeError, ValueError, OSError, ImportError) as exc:
                    stats["vector_count"] = 0
                    bundle.warnings.append(f"Vector indexing skipped: {exc}")
            ingested.append(stats)

    return {
        "scholar_id": scholar_id,
        "db_path": str(db_path),
        "with_vec": with_vec,
        "ingested": ingested,
        "skipped": skipped,
    }
