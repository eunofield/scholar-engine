"""Compile verified research drafts into Obsidian-compatible vault notes with YAML frontmatter & [[wikilinks]]."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from scholar_engine.config import resolve_scholar_dir
from scholar_engine.db.store import CorpusStore
from scholar_engine.verify.quote_verifier import verify_draft


_SLUG_RE = re.compile(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+")


class CompileVerificationError(RuntimeError):
    """Raised when a draft fails deterministic quote verification prior to vault compilation."""

    def __init__(self, report: dict[str, Any]) -> None:
        self.report = report
        super().__init__(
            f"Cannot compile unverified draft: {report['failed']} FAIL item(s) out of {report['total_claims']} claims."
        )


def _slugify(value: str) -> str:
    return _SLUG_RE.sub("-", value.strip()).strip("-").lower() or "untitled"


def compile_to_vault(
    scholar_id: str,
    topic_slug: str,
    draft_path: Path,
    *,
    base_dir: Path | None = None,
    category: str = "concepts",
) -> dict[str, Any]:
    """Verify a Markdown draft and compile it into vault/{category}/{topic_slug}.md."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    scholar_dir = resolve_scholar_dir(scholar_id, root)
    db_path = scholar_dir / "corpus.db"
    if not db_path.exists():
        raise FileNotFoundError(f"Corpus database not found: {db_path}")

    with CorpusStore(db_path) as store:
        report = verify_draft(store, scholar_id, draft_path)

    if not report["ok"]:
        raise CompileVerificationError(report)

    draft_text = Path(draft_path).read_text(encoding="utf-8").strip()
    cited_works = sorted({item["work_key"] for item in report["items"]})
    cited_anchors = [f"{item['work_key']}#{item['anchor']}" for item in report["items"]]

    wikilinks = [f"[[{scholar_id}]]"] + [
        f"[[{wk.replace(':', '-')}]]" for wk in cited_works
    ]

    frontmatter = {
        "scholar_id": scholar_id,
        "topic": topic_slug,
        "verified": True,
        "verified_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verified_claims": report["passed"],
        "anchor_only_claims": report.get("anchor_only", 0),
        "warned_claims": report["warned"],
        "sources": cited_works,
        "anchors": cited_anchors,
        "tags": ["scholar-engine", scholar_id, category],
    }

    fm_yaml = yaml.safe_dump(frontmatter, allow_unicode=True, sort_keys=False).strip()
    links_section = "\n".join(f"- {wl}" for wl in wikilinks)
    compiled_md = (
        f"---\n{fm_yaml}\n---\n\n"
        f"{draft_text}\n\n"
        f"## Related Wiki Links\n\n"
        f"{links_section}\n"
    )

    safe_slug = _slugify(topic_slug)
    target_dir = root / "vault" / category
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{safe_slug}.md"
    out_path.write_text(compiled_md, encoding="utf-8")

    return {
        "scholar_id": scholar_id,
        "topic": safe_slug,
        "output_path": str(out_path),
        "verified_claims": report["passed"],
        "anchor_only_claims": report.get("anchor_only", 0),
        "warned_claims": report["warned"],
        "wikilinks": wikilinks,
    }
