"""Automated ingestion QA gate and corpus confidence report generator."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from scholar_engine.config import load_manifest, resolve_scholar_dir
from scholar_engine.db.store import CorpusStore


def run_qa(
    scholar_id: str,
    base_dir: Path | None = None,
    *,
    seed: int = 42,
) -> dict[str, Any]:
    """Audit corpus.db against manifest QA thresholds and emit scholars/{id}/qa_report.md."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    scholar_dir = resolve_scholar_dir(scholar_id, root)
    manifest = load_manifest(scholar_id, root)
    db_path = scholar_dir / "corpus.db"
    if not db_path.exists():
        raise FileNotFoundError(f"Corpus database not found: {db_path}. Run `scholar ingest` first.")

    thresholds = manifest.indexing.qa_thresholds
    rng = random.Random(seed)

    work_reports: list[dict[str, Any]] = []
    overall_warnings: list[str] = []
    overall_status = "passed"

    with CorpusStore(db_path) as store:
        works = store.list_works()
        for w in works:
            wid = w["work_id"]
            p_rows = store.conn.execute(
                "SELECT passage_id, canonical_anchor, char_count, text_raw FROM passages WHERE work_id = ? ORDER BY seq_num",
                (wid,),
            ).fetchall()
            n_rows = store.conn.execute(
                "SELECT note_layer, COUNT(*) AS cnt FROM notes WHERE work_id = ? GROUP BY note_layer",
                (wid,),
            ).fetchall()

            total_p = len(p_rows)
            empty_p = sum(1 for r in p_rows if r["char_count"] == 0 or not r["text_raw"].strip())
            anchored_p = sum(1 for r in p_rows if r["canonical_anchor"])
            empty_ratio = (empty_p / total_p) if total_p else 1.0
            anchor_cov = (anchored_p / total_p) if total_p else 0.0
            notes_by_layer = {r["note_layer"]: r["cnt"] for r in n_rows}
            total_notes = sum(notes_by_layer.values())
            note_ratio = (total_notes / total_p) if total_p else 0.0

            work_warnings: list[str] = []
            if total_p == 0:
                work_warnings.append("Zero passages ingested.")
            if empty_ratio > thresholds.max_empty_passage_ratio:
                work_warnings.append(
                    f"Empty passage ratio {empty_ratio:.2%} exceeds threshold {thresholds.max_empty_passage_ratio:.2%}."
                )
            if anchor_cov < thresholds.min_anchor_coverage:
                work_warnings.append(
                    f"Anchor coverage {anchor_cov:.2%} below threshold {thresholds.min_anchor_coverage:.2%}."
                )

            w_status = "passed"
            if total_p == 0:
                w_status = "failed"
                overall_status = "failed"
            elif work_warnings:
                w_status = "warned"
                if overall_status == "passed":
                    overall_status = "warned"

            # Random spot check of up to N anchored passages
            anchored_rows = [r for r in p_rows if r["canonical_anchor"]]
            sample_k = min(thresholds.sample_spot_check, len(anchored_rows))
            spot_samples = [
                {
                    "passage_id": r["passage_id"],
                    "canonical_anchor": r["canonical_anchor"],
                    "snippet": r["text_raw"][:120],
                }
                for r in rng.sample(anchored_rows, sample_k)
            ] if sample_k > 0 else []

            work_reports.append(
                {
                    "work_id": wid,
                    "work_key": w["work_key"],
                    "edition_id": w["edition_id"],
                    "edition_tier": w["edition_tier"],
                    "language": w["language"],
                    "status": w_status,
                    "passage_count": total_p,
                    "empty_passage_ratio": round(empty_ratio, 4),
                    "anchor_coverage": round(anchor_cov, 4),
                    "note_count": total_notes,
                    "note_ratio": round(note_ratio, 4),
                    "notes_by_layer": notes_by_layer,
                    "warnings": work_warnings,
                    "spot_check_samples": spot_samples,
                }
            )
            overall_warnings.extend(f"[{wid}] {msg}" for msg in work_warnings)

    # Identify manifest sources not yet ingested
    ingested_ids = {w["work_id"] for w in work_reports}
    missing_sources = [
        {"work_id": s.work_id, "edition_tier": s.edition_tier, "adapter": s.adapter}
        for s in manifest.sources
        if s.work_id not in ingested_ids
    ]

    report = {
        "scholar_id": scholar_id,
        "status": overall_status,
        "work_count": len(work_reports),
        "works": work_reports,
        "missing_sources": missing_sources,
        "warnings": overall_warnings,
    }

    report_path = scholar_dir / "qa_report.md"
    report_path.write_text(_render_qa_markdown(report), encoding="utf-8")
    report["report_path"] = str(report_path)
    return report


def _render_qa_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = [
        f"# QA & Edition Confidence Report: `{report['scholar_id']}`",
        "",
        f"- **Overall Status**: `{report['status'].upper()}`",
        f"- **Ingested Editions**: {report['work_count']}",
        f"- **Pending / Missing Sources**: {len(report['missing_sources'])}",
        "",
        "## Edition Metrics",
        "",
        "| Work ID | Tier | Lang | Passages | Empty Rate | Anchor Coverage | Notes (Layers) | Status |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for w in report["works"]:
        layers = ", ".join(f"{k}:{v}" for k, v in w["notes_by_layer"].items()) or "0"
        lines.append(
            f"| `{w['work_id']}` | `{w['edition_tier']}` | `{w['language']}` | "
            f"{w['passage_count']} | {w['empty_passage_ratio']:.1%} | "
            f"{w['anchor_coverage']:.1%} | {w['note_count']} ({layers}) | `{w['status']}` |"
        )

    if report["warnings"]:
        lines.extend(["", "## Warnings", ""])
        for warn in report["warnings"]:
            lines.append(f"- {warn}")

    if report["missing_sources"]:
        lines.extend(["", "## Missing / Un-ingested Manifest Sources", ""])
        for m in report["missing_sources"]:
            lines.append(f"- `{m['work_id']}` (`{m['edition_tier']}`, adapter=`{m['adapter']}`)")

    lines.extend(["", "## Random Anchor Spot Check", ""])
    for w in report["works"]:
        lines.append(f"### `{w['work_id']}`")
        for s in w["spot_check_samples"][:5]:
            lines.append(f"- **[{s['canonical_anchor']}]** (`{s['passage_id']}`): {s['snippet']}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"
