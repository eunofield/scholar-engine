"""Problem-driven research workspace (Question Ledger) and dual-track cross-scholar verification."""

from __future__ import annotations

import re
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from scholar_engine.db.store import CorpusStore
from scholar_engine.retrieval.cross_search import discover_ingested_scholars
from scholar_engine.verify.quote_verifier import extract_citations, verify_single_claim


_SLUG_RE = re.compile(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+")
_PENDING_VERIFY_RE = re.compile(r"\[(?:待核验|TODO-VERIFY)\s*[:：]\s*([^\]]+)\]")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def _slugify(value: str) -> str:
    return _SLUG_RE.sub("-", value.strip()).strip("-").lower() or "topic"


def init_topic_workspace(
    topic_slug: str,
    question: str,
    *,
    base_dir: Path | None = None,
    scholars: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Create vault/topics/{topic_slug}/ with a structured Question Ledger."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    safe_slug = _slugify(topic_slug)
    topic_dir = root / "vault" / "topics" / safe_slug
    (topic_dir / "drafts").mkdir(parents=True, exist_ok=True)

    ledger_path = topic_dir / "ledger.md"
    created = False
    related_scholars = scholars or discover_ingested_scholars(root)

    if not ledger_path.exists() or force:
        fm = {
            "topic": safe_slug,
            "question": question,
            "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scholars": related_scholars,
            "status": "active",
            "tags": ["scholar-engine", "problem-driven", safe_slug],
        }
        fm_yaml = yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip()
        scholar_links = (
            "\n".join(f"- [[{s}]]" for s in related_scholars)
            if related_scholars
            else "- （尚未关联学者库，可按需添加）"
        )
        body = f"""---
{fm_yaml}
---

# 研究问题：{question}

## 1. 核心问题与子问题拆解

- **主问题**：{question}
- **子问题 1**：
- **子问题 2**：

## 2. 跨学者立场与已核实引证

| 思想家 / 文献 | 核心立场 | 关键论证与原典引证 | 注释层级说明 |
| --- | --- | --- | --- |

## 3. 论证张力与待查文献清单

- [ ] [待核验: 在此处记录尚未找到原文底本的线索或待读论文]

## 4. 写作提纲与草稿

- 草稿目录：`vault/topics/{safe_slug}/drafts/`

## 关联学者

{scholar_links}
"""
        ledger_path.write_text(body, encoding="utf-8")
        created = True

    return {
        "topic": safe_slug,
        "question": question,
        "topic_dir": str(topic_dir),
        "ledger_path": str(ledger_path),
        "created": created,
        "scholars": related_scholars,
    }


def verify_topic_draft(
    draft_path: Path,
    *,
    base_dir: Path | None = None,
    scholars: list[str] | None = None,
) -> dict[str, Any]:
    """Dual-track verifier for problem-driven drafts spanning multiple scholars.

    Track 1: Routes each `[@work_key#anchor]` claim in O(C) to its owning scholar DB.
    Track 2: Catalogs all `[待核验: ...]` / `[TODO-VERIFY: ...]` markers separately.
    """
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    text = Path(draft_path).read_text(encoding="utf-8")
    target_scholars = scholars or discover_ingested_scholars(root)

    pending_leads: list[dict[str, Any]] = []
    in_fence = False
    fence_marker = ""
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif stripped.startswith(fence_marker):
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue
        masked_line = _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)
        for m in _PENDING_VERIFY_RE.finditer(masked_line):
            pending_leads.append({"line_num": lineno, "note": m.group(1).strip()})

    claims = extract_citations(text)
    if not claims:
        return {
            "draft_path": str(draft_path),
            "ok": True,
            "total_claims": 0,
            "passed": 0,
            "anchor_only": 0,
            "warned": 0,
            "failed": 0,
            "items": [],
            "pending_verification_count": len(pending_leads),
            "pending_leads": pending_leads,
        }

    work_to_scholar: dict[str, str] = {}
    for sid in target_scholars:
        db_path = root / "scholars" / sid / "corpus.db"
        if not db_path.exists():
            continue
        with CorpusStore(db_path) as store:
            for w in store.list_works():
                work_to_scholar[w["work_key"]] = sid

    stores: dict[str, CorpusStore] = {}
    all_items: list[dict[str, Any]] = []
    try:
        for c in claims:
            sid = work_to_scholar.get(c.work_key)
            if sid is None and ":" in c.work_key:
                prefix = c.work_key.split(":", 1)[0]
                if (root / "scholars" / prefix / "corpus.db").exists():
                    sid = prefix
            if sid is None:
                all_items.append(
                    {
                        "line_num": c.line_num,
                        "work_key": c.work_key,
                        "anchor": c.anchor,
                        "quote": c.quote,
                        "status": "FAIL",
                        "score": 0.0 if c.quote else None,
                        "matched_edition": None,
                        "scholar_id": None,
                        "reason": f"No ingested scholar database contains work '{c.work_key}'.",
                        "diff": None,
                    }
                )
                continue

            if sid not in stores:
                stores[sid] = CorpusStore(root / "scholars" / sid / "corpus.db")
            v_item = verify_single_claim(stores[sid], sid, c)
            item_dict = asdict(v_item)
            item_dict["scholar_id"] = sid
            all_items.append(item_dict)
    finally:
        for st in stores.values():
            st.close()

    passed = sum(1 for i in all_items if i["status"] == "PASS")
    anchor_only = sum(1 for i in all_items if i["status"] == "ANCHOR_ONLY")
    warned = sum(1 for i in all_items if i["status"] == "WARN")
    failed = sum(1 for i in all_items if i["status"] == "FAIL")

    return {
        "draft_path": str(draft_path),
        "ok": failed == 0,
        "total_claims": len(all_items),
        "passed": passed,
        "anchor_only": anchor_only,
        "warned": warned,
        "failed": failed,
        "items": all_items,
        "pending_verification_count": len(pending_leads),
        "pending_leads": pending_leads,
    }
