"""Kanseki Repository (漢籍リポジトリ / KRP) parser for classical Chinese texts.

Parses KRP Org-style headers, <pb:KR...> folio/page anchors, heading hierarchy,
multi-volume glob collections, and extracts interlinear double-line commentary
(e.g. (夹注) or 〔注〕) into notes without polluting passages.text_raw.
"""

from __future__ import annotations

import glob as globlib
import re
import subprocess
from pathlib import Path

from scholar_engine.adapters.base import BaseAdapter, ParsedWorkBundle
from scholar_engine.config import ScholarManifest, SourceConfig
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


_KRP_HEADING_RE = re.compile(r"^(\*{1,3})\s+(.+?)\s*$")
_KRP_PB_RE = re.compile(r"<pb:([^>]+)>")
_KRP_MD_RE = re.compile(r"<md:[^>]+>")
_KRP_COMMENTARY_RE = re.compile(r"(?:\(([^()]+)\)|〔([^〕]+)〕)")
_GLOB_CHARS = ("*", "?", "[")


def _strip_krp_commentary(text: str) -> tuple[str, list[str]]:
    """Strip interlinear commentary markers while returning extracted note strings."""
    extracted: list[str] = []

    def _capture(m: re.Match[str]) -> str:
        txt = (m.group(1) or m.group(2) or "").strip()
        if txt:
            extracted.append(txt)
        return ""

    clean_body = _KRP_COMMENTARY_RE.sub(_capture, text).strip()
    return clean_body, extracted


class KanripoAdapter(BaseAdapter):
    adapter_name = "kanripo"

    def _resolve_paths(
        self, source: SourceConfig, scholar_dir: Path, file_path: Path | None = None
    ) -> list[Path]:
        if file_path is not None:
            return [Path(file_path)]
        if source.local_path:
            raw_pattern = source.local_path
            if any(ch in raw_pattern for ch in _GLOB_CHARS):
                pattern = (
                    raw_pattern
                    if Path(raw_pattern).is_absolute()
                    else str(scholar_dir / raw_pattern)
                )
                matches = sorted(Path(m) for m in globlib.glob(pattern) if Path(m).is_file())
                if matches:
                    return matches
                raise FileNotFoundError(f"No KRP local files matched '{pattern}'")
            p = Path(raw_pattern)
            if not p.is_absolute():
                p = scholar_dir / p
            if p.exists():
                return [p]
            raise FileNotFoundError(f"KRP local file not found: {p}")
        if source.repo and source.file_glob:
            cache_root = scholar_dir.parent.parent / ".cache" / "repos"
            slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", source.repo.rstrip("/").split("/")[-1])
            repo_dir = cache_root / slug
            if not repo_dir.exists():
                cache_root.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ["git", "clone", "--depth", "1", source.repo, str(repo_dir)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            matches = sorted(p for p in repo_dir.glob(source.file_glob) if p.is_file())
            if matches:
                return matches
            raise FileNotFoundError(f"No KRP files matched '{source.file_glob}' in {repo_dir}")
        raise ValueError(f"KRP source '{source.work_id}' must specify local_path or repo+file_glob.")

    def _resolve_path(
        self, source: SourceConfig, scholar_dir: Path, file_path: Path | None = None
    ) -> Path:
        return self._resolve_paths(source, scholar_dir, file_path=file_path)[0]

    def parse(
        self,
        source: SourceConfig,
        manifest: ScholarManifest,
        scholar_dir: Path,
        *,
        file_path: Path | None = None,
    ) -> ParsedWorkBundle:
        krp_paths = self._resolve_paths(source, scholar_dir, file_path=file_path)
        multi_file = len(krp_paths) > 1

        first_lines = krp_paths[0].read_text(encoding="utf-8").splitlines()
        work_id = source.work_id
        title_orig = source.title_orig or krp_paths[0].stem
        for line in first_lines[:20]:
            if line.startswith("#+TITLE:"):
                title_orig = line.split(":", 1)[1].strip() or title_orig
                break

        work = WorkRecord(
            work_id=work_id,
            scholar_id=manifest.scholar_id,
            work_key=source.work_key,
            title_orig=title_orig,
            title_zh=source.title_zh or title_orig,
            edition_id=source.edition_id,
            edition_tier=source.edition_tier,
            language=source.language or "lzh",
            citation_scheme=source.citation_scheme or "krp",
            source_type="kanripo",
            source_uri=source.repo or str(krp_paths[0]),
            zotero_item_key=source.zotero_item_key,
            work_category=source.effective_work_category,
            work_priority=source.effective_work_priority,
            biblio_json=source.biblio.model_dump_json(exclude_none=True) if source.biblio else None,
        )

        toc_nodes: list[TocNodeRecord] = []
        passages: list[PassageRecord] = []
        notes: list[NoteRecord] = []
        toc_stack: list[tuple[int, str]] = []

        current_toc_id: str | None = None
        current_pb: str | None = None
        toc_seq = 0
        passage_seq = 0
        note_seq = 0
        line_in_pb = 0

        for file_idx, krp_path in enumerate(krp_paths):
            lines = (
                first_lines
                if file_idx == 0
                else krp_path.read_text(encoding="utf-8").splitlines()
            )
            for lineno, raw_line in enumerate(lines, start=1):
                stripped = raw_line.strip()
                if not stripped or stripped.startswith("#"):
                    continue

                m_head = _KRP_HEADING_RE.match(stripped)
                if m_head:
                    level = len(m_head.group(1))
                    title = m_head.group(2).strip()
                    while toc_stack and toc_stack[-1][0] >= level:
                        toc_stack.pop()
                    parent_id = toc_stack[-1][1] if toc_stack else None
                    toc_seq += 1
                    node_id = f"{work_id}:toc:{toc_seq}"
                    toc_nodes.append(
                        TocNodeRecord(
                            node_id=node_id,
                            work_id=work_id,
                            parent_id=parent_id,
                            level=level,
                            seq_num=toc_seq,
                            title=title,
                            start_anchor=current_pb,
                        )
                    )
                    toc_stack.append((level, node_id))
                    current_toc_id = node_id
                    continue

                # Update <pb:...> folio/page anchor
                m_pb = _KRP_PB_RE.search(stripped)
                if m_pb:
                    current_pb = m_pb.group(1).strip()
                    line_in_pb = 0
                    stripped = _KRP_PB_RE.sub("", stripped).strip()
                    if not stripped:
                        continue

                stripped = _KRP_MD_RE.sub("", stripped).replace("¶", "").strip()
                if not stripped:
                    continue

                line_in_pb += 1
                anchor = f"{current_pb}:{line_in_pb}" if current_pb else f"L{lineno}"
                clean_body, inline_notes = _strip_krp_commentary(stripped)
                if not clean_body:
                    continue

                passage_seq += 1
                passage_id = f"{work_id}:p:{passage_seq:05d}"
                local_locator = (
                    f"{krp_path.name}:line:{lineno}" if multi_file else f"line:{lineno}"
                )
                passages.append(
                    PassageRecord(
                        passage_id=passage_id,
                        work_id=work_id,
                        toc_node_id=current_toc_id,
                        seq_num=passage_seq,
                        canonical_anchor=anchor,
                        local_locator=local_locator,
                        page_num=None,
                        text_raw=clean_body,
                        text_norm=normalize_text(
                            clean_body,
                            work.language,
                            opencc_profile=manifest.indexing.zh_opencc_profile,
                            for_fts=True,
                        ),
                        char_count=len(clean_body),
                    )
                )

                for nt_txt in inline_notes:
                    note_seq += 1
                    notes.append(
                        NoteRecord(
                            note_id=f"{work_id}:n:{note_seq:05d}",
                            work_id=work_id,
                            passage_id=passage_id,
                            note_marker=str(note_seq),
                            note_layer=source.default_note_layer,
                            canonical_anchor=anchor,
                            page_num=None,
                            text_raw=nt_txt,
                            text_norm=normalize_text(
                                nt_txt,
                                work.language,
                                opencc_profile=manifest.indexing.zh_opencc_profile,
                                for_fts=True,
                            ),
                        )
                    )

        # Backfill ToC anchor ranges
        by_toc: dict[str, list[PassageRecord]] = {}
        for p in passages:
            if p.toc_node_id:
                by_toc.setdefault(p.toc_node_id, []).append(p)
        for node in toc_nodes:
            anchors = [p.canonical_anchor for p in by_toc.get(node.node_id, []) if p.canonical_anchor]
            if anchors:
                node.start_anchor = anchors[0]
                node.end_anchor = anchors[-1]

        return ParsedWorkBundle(
            work=work,
            toc_nodes=toc_nodes,
            passages=passages,
            notes=notes,
        )
