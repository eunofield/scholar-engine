"""Markdown / plain-text fast ingestion adapter with heading ToC, anchor splitting, and footnotes."""

from __future__ import annotations

import re
from pathlib import Path

from scholar_engine.adapters.base import BaseAdapter, ParsedWorkBundle
from scholar_engine.config import ScholarManifest, SourceConfig
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_FOOTNOTE_DEF_RE = re.compile(r"^\[\^([^\]]+)\]:\s*(.+)$")
_FOOTNOTE_REF_RE = re.compile(r"\[\^([^\]]+)\]")
_DEFAULT_ANCHOR_RE = re.compile(
    r"(?:[\[【(]\s*)((?:\d{1,4}\s*[a-eA-E](?:\s*\d{1,2})?)|(?:[AB]\s*\d{1,3})|(?:SZ\s*\d{1,3}))(?:\s*[\]】)])"
)
_CJK_LANGS = {"zh", "lzh", "zh-cn", "zh-tw", "ja", "ko"}


def _anchor_group(match: re.Match[str]) -> str:
    return (match.group(1) if match.lastindex else match.group(0)).strip()


class MarkdownRawAdapter(BaseAdapter):
    adapter_name = "markdown_raw"

    def parse(
        self,
        source: SourceConfig,
        manifest: ScholarManifest,
        scholar_dir: Path,
        *,
        file_path: Path | None = None,
    ) -> ParsedWorkBundle:
        md_path = Path(file_path) if file_path is not None else self._resolve_local(source, scholar_dir)
        raw_text = md_path.read_text(encoding="utf-8")

        work_id = source.work_id
        work = WorkRecord(
            work_id=work_id,
            scholar_id=manifest.scholar_id,
            work_key=source.work_key,
            title_orig=source.title_orig or md_path.stem,
            title_zh=source.title_zh,
            edition_id=source.edition_id,
            edition_tier=source.edition_tier,
            language=source.language,
            citation_scheme=source.citation_scheme or manifest.citation_scheme,
            source_type="markdown",
            source_uri=str(md_path),
            zotero_item_key=source.zotero_item_key,
            work_category=source.effective_work_category,
            work_priority=source.effective_work_priority,
            biblio_json=source.biblio.model_dump_json(exclude_none=True) if source.biblio else None,
        )

        anchor_re = (
            re.compile(source.effective_margin_anchor_regex)
            if source.effective_margin_anchor_regex
            else _DEFAULT_ANCHOR_RE
        )
        soft_joiner = "" if (source.language or "").lower() in _CJK_LANGS else " "

        lines = raw_text.splitlines()
        footnote_defs: dict[str, str] = {}
        body_lines: list[tuple[int, str]] = []
        current_fn_key: str | None = None

        for lineno, line in enumerate(lines, start=1):
            m_fn = _FOOTNOTE_DEF_RE.match(line.strip())
            if m_fn:
                current_fn_key = m_fn.group(1).strip()
                footnote_defs[current_fn_key] = m_fn.group(2).strip()
                continue
            if current_fn_key is not None and line.startswith(("    ", "\t")):
                footnote_defs[current_fn_key] += soft_joiner + line.strip()
                continue
            current_fn_key = None
            body_lines.append((lineno, line))

        toc_nodes: list[TocNodeRecord] = []
        passages: list[PassageRecord] = []
        notes: list[NoteRecord] = []
        warnings: list[str] = []

        toc_stack: list[tuple[int, str]] = []
        current_toc_id: str | None = None
        current_anchor: str | None = None
        para_buf: list[tuple[int, str]] = []
        toc_seq = 0
        passage_seq = 0
        note_seq = 0
        used_fn_keys: set[str] = set()

        def _emit_segment(seg_text: str, seg_anchor: str | None, start_line: int, end_line: int) -> None:
            nonlocal passage_seq, note_seq
            fn_refs = _FOOTNOTE_REF_RE.findall(seg_text)
            clean_text = _FOOTNOTE_REF_RE.sub("", seg_text).strip()
            if not clean_text:
                return

            passage_seq += 1
            passage_id = f"{work_id}:p:{passage_seq:05d}"
            text_norm = normalize_text(
                clean_text,
                source.language,
                opencc_profile=manifest.indexing.zh_opencc_profile,
                for_fts=True,
            )
            passages.append(
                PassageRecord(
                    passage_id=passage_id,
                    work_id=work_id,
                    toc_node_id=current_toc_id,
                    seq_num=passage_seq,
                    canonical_anchor=seg_anchor,
                    local_locator=f"line:{start_line}-{end_line}",
                    page_num=None,
                    text_raw=clean_text,
                    text_norm=text_norm,
                    char_count=len(clean_text),
                )
            )

            for fn_key in fn_refs:
                fn_text = footnote_defs.get(fn_key)
                if fn_text:
                    used_fn_keys.add(fn_key)
                    note_seq += 1
                    notes.append(
                        NoteRecord(
                            note_id=f"{work_id}:n:{note_seq:05d}",
                            work_id=work_id,
                            passage_id=passage_id,
                            note_marker=fn_key,
                            note_layer=source.default_note_layer,
                            canonical_anchor=seg_anchor,
                            page_num=None,
                            text_raw=fn_text,
                            text_norm=normalize_text(
                                fn_text,
                                source.language,
                                opencc_profile=manifest.indexing.zh_opencc_profile,
                                for_fts=True,
                            ),
                        )
                    )

        def flush_paragraph() -> None:
            nonlocal current_anchor
            if not para_buf:
                return
            start_line = para_buf[0][0]
            end_line = para_buf[-1][0]
            joined = soft_joiner.join(text.strip() for _, text in para_buf).strip()
            para_buf.clear()
            if not joined:
                return

            matches = list(anchor_re.finditer(joined))
            if not matches:
                _emit_segment(joined, current_anchor, start_line, end_line)
                return

            if len(matches) == 1:
                current_anchor = _anchor_group(matches[0])
                _emit_segment(joined, current_anchor, start_line, end_line)
                return

            # Split multi-anchor paragraph at subsequent anchor boundaries
            for idx, m_anc in enumerate(matches):
                seg_start = 0 if idx == 0 else m_anc.start()
                seg_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(joined)
                current_anchor = _anchor_group(m_anc)
                _emit_segment(joined[seg_start:seg_end].strip(), current_anchor, start_line, end_line)

        for lineno, line in body_lines:
            stripped = line.strip()
            if not stripped:
                flush_paragraph()
                continue
            m_head = _HEADING_RE.match(stripped)
            if m_head:
                flush_paragraph()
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
                    )
                )
                toc_stack.append((level, node_id))
                current_toc_id = node_id
                continue

            para_buf.append((lineno, stripped))

        flush_paragraph()

        # Any unreferenced footnotes still get stored cleanly
        for fn_key, fn_text in footnote_defs.items():
            if fn_key not in used_fn_keys:
                note_seq += 1
                notes.append(
                    NoteRecord(
                        note_id=f"{work_id}:n:{note_seq:05d}",
                        work_id=work_id,
                        passage_id=None,
                        note_marker=fn_key,
                        note_layer=source.default_note_layer,
                        canonical_anchor=None,
                        page_num=None,
                        text_raw=fn_text,
                        text_norm=normalize_text(
                            fn_text,
                            source.language,
                            opencc_profile=manifest.indexing.zh_opencc_profile,
                            for_fts=True,
                        ),
                    )
                )

        # Backfill ToC anchor bounds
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
            warnings=warnings,
        )

    @staticmethod
    def _resolve_local(source: SourceConfig, scholar_dir: Path) -> Path:
        if not source.local_path:
            raise ValueError(f"Markdown source '{source.work_id}' requires local_path.")
        p = Path(source.local_path)
        if not p.is_absolute():
            p = scholar_dir / p
        if not p.exists():
            raise FileNotFoundError(f"Markdown file not found: {p}")
        return p
