"""MinerU local PDF adapter and humanities monograph post-processor.

Supports:
1. Local MinerU CLI invocation with MINERU_MODEL_SOURCE=modelscope and Apple Silicon acceleration.
2. Intermediate caching of content_list.json under scholars/{id}/parsed/ for repeatable post-processing.
3. Humanities post-processing:
   - Bottom-of-page footnote separation into independent notes (strictly stripped from passages).
   - Cross-page long footnote merging when continuation lacks a new marker and previous note is unclosed.
   - Western OCR line-break hyphenation repair.
   - Margin anchor extraction (Bekker, Stephanus, AA, KrV A/B, SZ) into canonical_anchor & anchor_map.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import statistics
import subprocess
from pathlib import Path
from typing import Any

from scholar_engine.adapters.base import BaseAdapter, ParsedWorkBundle
from scholar_engine.config import MineruPostprocConfig, ScholarManifest, SourceConfig
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


_DEFAULT_FOOTNOTE_MARKER_RE = re.compile(
    r"^(?:[\u2460-\u2473]|\[\d{1,3}\]|（\d{1,3}）|\(\d{1,3}\)|\d{1,3}[、.\s]+|[*†‡]\s*)"
)
_STRICT_FOOTNOTE_MARKER_RE = re.compile(
    r"^(?:[\u2460-\u2473]|\[\d{1,3}\]|（\d{1,3}）|[*†‡]\s*)"
)
_HYPHEN_WRAP_RE = re.compile(r"([A-Za-zÀ-ÖØ-öø-ÿ])-\s*\n\s*([a-zà-öø-ÿ])")
_SENTENCE_END_CHARS = tuple("。？！.?!…」』”’）)")
_WS_RE = re.compile(r"\s+")
_CJK_LANGS = {"zh", "lzh", "zh-cn", "zh-tw", "ja", "ko"}


def _clean_text(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def _repair_hyphenation(text: str, language: str) -> str:
    """Join soft line-break hyphenated words in Western OCR outputs."""
    if (language or "").lower() in _CJK_LANGS:
        return text
    return _HYPHEN_WRAP_RE.sub(r"\1\2", text)


def _block_page_num(block: dict[str, Any]) -> int:
    if "page_idx" in block and block["page_idx"] is not None:
        return int(block["page_idx"]) + 1
    if "page_num" in block and block["page_num"] is not None:
        return int(block["page_num"])
    return 1


def _is_page_skipped(page_num_1based: int, skip_ranges: list[list[int]]) -> bool:
    return any(len(rng) == 2 and rng[0] <= page_num_1based <= rng[1] for rng in skip_ranges)


def _compute_page_stats(
    content_list: list[dict[str, Any]],
) -> tuple[dict[int, float], dict[int, float | None]]:
    """Pre-scan per-page max bbox height and median body text font size."""
    heights: dict[int, float] = {}
    fonts_by_page: dict[int, list[float]] = {}
    for block in content_list:
        pg = _block_page_num(block)
        if block.get("page_height"):
            heights[pg] = max(heights.get(pg, 1000.0), float(block["page_height"]))
        bbox = block.get("bbox")
        if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
            heights[pg] = max(heights.get(pg, 1000.0), float(bbox[3]))
        btype = str(block.get("type") or "text").lower()
        if btype == "text" and block.get("font_size"):
            fonts_by_page.setdefault(pg, []).append(float(block["font_size"]))

    medians: dict[int, float | None] = {
        pg: statistics.median(vals) if vals else None
        for pg, vals in fonts_by_page.items()
    }
    return heights, medians


def _is_footnote_block(
    block: dict[str, Any],
    footnote_re: re.Pattern[str],
    *,
    page_height: float = 1000.0,
    median_font: float | None = None,
    has_custom_re: bool = False,
) -> bool:
    btype = str(block.get("type") or "").lower()
    if btype in ("footnote", "page_footnote", "footer_note"):
        return True
    if btype in ("header", "footer", "page_number", "aside_text"):
        return False

    text = _clean_text(str(block.get("text") or ""))
    if not text:
        return False
    bbox = block.get("bbox")
    eff_height = float(block.get("page_height") or page_height or 1000.0)
    is_bottom = isinstance(bbox, (list, tuple)) and len(bbox) == 4 and float(bbox[1]) >= eff_height * 0.78
    if not is_bottom:
        return False

    raw_font = block.get("font_size")
    if raw_font is not None:
        font_size = float(raw_font)
        is_small = font_size <= 9.5 or (median_font is not None and font_size <= median_font * 0.88)
        return is_small

    # Without font_size metadata, avoid misclassifying normal numbered lists ("1. ...") as footnotes
    marker_re = footnote_re if has_custom_re else _STRICT_FOOTNOTE_MARKER_RE
    return bool(marker_re.match(text))


def _ends_complete_sentence(text: str) -> bool:
    stripped = text.rstrip()
    return bool(stripped) and stripped.endswith(_SENTENCE_END_CHARS)


def _extract_anchor_group(match: re.Match[str]) -> str:
    return _clean_text(match.group(1) if match.lastindex else match.group(0))


def parse_mineru_content_list(
    content_list: list[dict[str, Any]],
    source: SourceConfig,
    manifest: ScholarManifest,
    *,
    source_uri: str | None = None,
) -> ParsedWorkBundle:
    """Pure, deterministic humanities post-processor over MinerU content_list.json."""
    cfg = source.mineru_postproc or MineruPostprocConfig()
    anchor_pattern = source.effective_margin_anchor_regex
    anchor_re = re.compile(anchor_pattern) if anchor_pattern else None
    has_custom_fn_re = bool(cfg.footnote_marker_regex)
    fn_re = (
        re.compile(cfg.footnote_marker_regex)
        if cfg.footnote_marker_regex
        else _DEFAULT_FOOTNOTE_MARKER_RE
    )
    toc_re = re.compile(cfg.toc_heading_regex) if cfg.toc_heading_regex else None

    work_id = source.work_id
    citation_scheme = source.citation_scheme or manifest.citation_scheme
    work = WorkRecord(
        work_id=work_id,
        scholar_id=manifest.scholar_id,
        work_key=source.work_key,
        title_orig=source.title_orig or source.work_key,
        title_zh=source.title_zh,
        edition_id=source.edition_id,
        edition_tier=source.edition_tier,
        language=source.language,
        citation_scheme=citation_scheme,
        source_type="mineru_pdf",
        source_uri=source_uri or source.local_path,
        zotero_item_key=source.zotero_item_key,
        work_category=source.effective_work_category,
        work_priority=source.effective_work_priority,
        biblio_json=source.biblio.model_dump_json(exclude_none=True) if source.biblio else None,
    )

    page_heights, page_medians = _compute_page_stats(content_list)

    toc_nodes: list[TocNodeRecord] = []
    passages: list[PassageRecord] = []
    notes: list[NoteRecord] = []
    warnings: list[str] = []

    current_anchor: str | None = None
    current_toc_id: str | None = None
    toc_stack: list[tuple[int, str]] = []
    toc_seq = 0
    passage_seq = 0
    note_seq = 0
    last_passage_id_on_page: dict[int, str] = {}

    for block_idx, block in enumerate(content_list):
        page_num = _block_page_num(block)
        if _is_page_skipped(page_num, cfg.skip_page_ranges):
            continue

        btype = str(block.get("type") or "text").lower()
        if btype in ("header", "footer", "page_number", "discarded", "image", "image_caption"):
            continue

        raw_str = _repair_hyphenation(str(block.get("text") or ""), source.language)
        raw_text = _clean_text(raw_str)
        if not raw_text:
            continue

        # 1. Footnote blocks (including cross-page long footnote merging)
        if _is_footnote_block(
            block,
            fn_re,
            page_height=page_heights.get(page_num, 1000.0),
            median_font=page_medians.get(page_num),
            has_custom_re=has_custom_fn_re,
        ):
            m_fn = fn_re.match(raw_text)
            if (
                not m_fn
                and cfg.merge_cross_page_footnotes
                and notes
                and not _ends_complete_sentence(notes[-1].text_raw)
            ):
                prev = notes[-1]
                sep = "" if source.language in ("zh", "lzh") else " "
                merged_raw = f"{prev.text_raw}{sep}{raw_text}".strip()
                prev.text_raw = merged_raw
                prev.text_norm = normalize_text(
                    merged_raw,
                    source.language,
                    opencc_profile=manifest.indexing.zh_opencc_profile,
                    for_fts=True,
                )
                continue

            marker: str | None = None
            fn_body = raw_text
            if m_fn:
                marker = m_fn.group(0).strip().strip("[]（）().、")
                fn_body = raw_text[m_fn.end() :].strip() or raw_text

            note_seq += 1
            notes.append(
                NoteRecord(
                    note_id=f"{work_id}:n:{note_seq:05d}",
                    work_id=work_id,
                    passage_id=last_passage_id_on_page.get(page_num) or (passages[-1].passage_id if passages else None),
                    note_marker=marker or str(note_seq),
                    note_layer=source.default_note_layer,
                    canonical_anchor=current_anchor,
                    page_num=page_num,
                    text_raw=fn_body,
                    text_norm=normalize_text(
                        fn_body,
                        source.language,
                        opencc_profile=manifest.indexing.zh_opencc_profile,
                        for_fts=True,
                    ),
                )
            )
            continue

        # 2. Margin-only anchor blocks (e.g. a dedicated sidebar block containing only "1028a10" or "AA IV 421")
        if btype in ("margin", "aside_anchor", "sidebar") and anchor_re:
            m_anc = anchor_re.search(raw_text)
            if m_anc:
                current_anchor = _extract_anchor_group(m_anc)
                continue

        # 3. Structural ToC headings
        text_level = block.get("text_level")
        is_heading = (isinstance(text_level, int) and text_level >= 1) or bool(
            toc_re and toc_re.search(raw_text)
        )
        if is_heading:
            level = int(text_level) if isinstance(text_level, int) and text_level >= 1 else 1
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
                    title=raw_text,
                    page_start=page_num,
                )
            )
            toc_stack.append((level, node_id))
            current_toc_id = node_id
            continue

        # 4. Regular body passage: extract margin anchor if present
        passage_text = raw_text
        if anchor_re:
            m_anc = anchor_re.search(passage_text)
            if m_anc:
                current_anchor = _extract_anchor_group(m_anc)
                if cfg.strip_anchor_from_text:
                    passage_text = _clean_text(
                        passage_text[: m_anc.start()] + " " + passage_text[m_anc.end() :]
                    )
        elif citation_scheme in ("author-year-page", "journal"):
            current_anchor = f"p.{page_num + cfg.page_offset}"

        if not passage_text:
            continue

        passage_seq += 1
        passage_id = f"{work_id}:p:{passage_seq:05d}"
        passages.append(
            PassageRecord(
                passage_id=passage_id,
                work_id=work_id,
                toc_node_id=current_toc_id,
                seq_num=passage_seq,
                canonical_anchor=current_anchor,
                local_locator=f"page:{page_num}/block:{block_idx}",
                page_num=page_num,
                text_raw=passage_text,
                text_norm=normalize_text(
                    passage_text,
                    source.language,
                    opencc_profile=manifest.indexing.zh_opencc_profile,
                    for_fts=True,
                ),
                char_count=len(passage_text),
            )
        )
        last_passage_id_on_page[page_num] = passage_id

    # Backfill ToC anchor and page bounds
    by_toc: dict[str, list[PassageRecord]] = {}
    for p in passages:
        if p.toc_node_id:
            by_toc.setdefault(p.toc_node_id, []).append(p)
    for node in toc_nodes:
        ps = by_toc.get(node.node_id, [])
        anchors = [p.canonical_anchor for p in ps if p.canonical_anchor]
        pages = [p.page_num for p in ps if p.page_num is not None]
        if anchors:
            node.start_anchor = anchors[0]
            node.end_anchor = anchors[-1]
        if pages:
            node.page_start = node.page_start or min(pages)
            node.page_end = max(pages)

    if not passages:
        warnings.append(f"MinerU post-processor extracted 0 passages for {work_id}.")

    return ParsedWorkBundle(
        work=work,
        toc_nodes=toc_nodes,
        passages=passages,
        notes=notes,
        warnings=warnings,
    )


class MineruPdfAdapter(BaseAdapter):
    adapter_name = "mineru_pdf"

    def _find_cached_content_list(self, cache_dir: Path, pdf_stem: str) -> Path | None:
        candidates = list(cache_dir.rglob(f"*{pdf_stem}*content_list.json"))
        if not candidates:
            candidates = list(cache_dir.rglob("*content_list.json"))
        return min(candidates) if candidates else None

    def _run_mineru_cli(
        self,
        pdf_path: Path,
        cache_dir: Path,
        cfg: MineruPostprocConfig,
    ) -> Path:
        mineru_bin = shutil.which("mineru") or shutil.which("magic-pdf")
        if not mineru_bin:
            raise RuntimeError(
                "Local MinerU CLI not installed. Install with `uv sync --extra pdf` "
                "or place a pre-parsed *_content_list.json in scholars/{id}/parsed/."
            )
        cache_dir.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        if cfg.model_source:
            env.setdefault("MINERU_MODEL_SOURCE", cfg.model_source)

        cmd = [
            mineru_bin,
            "-p",
            str(pdf_path),
            "-o",
            str(cache_dir),
            "-b",
            cfg.backend or "pipeline",
        ]
        subprocess.run(cmd, check=True, env=env, capture_output=True, text=True)
        found = self._find_cached_content_list(cache_dir, pdf_path.stem)
        if not found:
            raise FileNotFoundError(f"MinerU completed but no content_list.json found in {cache_dir}")
        return found

    def parse(
        self,
        source: SourceConfig,
        manifest: ScholarManifest,
        scholar_dir: Path,
        *,
        file_path: Path | None = None,
    ) -> ParsedWorkBundle:
        if file_path is not None:
            target = Path(file_path)
        else:
            if not source.local_path:
                raise ValueError(f"MinerU source '{source.work_id}' requires local_path.")
            target = Path(source.local_path)
            if not target.is_absolute():
                target = scholar_dir / target

        if target.suffix.lower() == ".json":
            if not target.exists():
                raise FileNotFoundError(f"MinerU JSON file not found: {target}")
            content_list = json.loads(target.read_text(encoding="utf-8"))
            return parse_mineru_content_list(content_list, source, manifest, source_uri=str(target))

        safe_work = re.sub(r"[^a-zA-Z0-9._-]+", "_", source.work_id)
        cache_dir = scholar_dir / "parsed" / safe_work
        cached = self._find_cached_content_list(cache_dir, target.stem)
        if cached is not None:
            content_list = json.loads(cached.read_text(encoding="utf-8"))
            return parse_mineru_content_list(content_list, source, manifest, source_uri=str(target))

        if not target.exists():
            raise FileNotFoundError(f"Local PDF not found: {target}")

        cfg = source.mineru_postproc or MineruPostprocConfig()
        json_path = self._run_mineru_cli(target, cache_dir, cfg)
        content_list = json.loads(json_path.read_text(encoding="utf-8"))
        return parse_mineru_content_list(content_list, source, manifest, source_uri=str(target))
