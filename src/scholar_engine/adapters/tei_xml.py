"""Lightweight lxml TEI-XML adapter supporting Perseus milestones and DTS citeStructure.

Strictly avoids MyCapytain / MyDapytains. Separates <note> subtrees from passages
and maintains a current_anchor state machine across empty <milestone> / <pb> elements.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from lxml import etree

from scholar_engine.adapters.base import BaseAdapter, ParsedWorkBundle
from scholar_engine.config import ScholarManifest, SourceConfig
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


TEI_NS = "http://www.tei-c.org/ns/1.0"
NS = {"tei": TEI_NS}
_WS_RE = re.compile(r"\s+")


def _local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _clean_ws(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def _detect_note_layer(note_el: etree._Element, default_layer: str) -> str:
    ntype = (note_el.get("type") or note_el.get("resp") or "").lower()
    if any(k in ntype for k in ("apparatus", "crit", "var", "ms")):
        return "apparatus"
    if any(k in ntype for k in ("trans", "tr")):
        return "translator"
    if any(k in ntype for k in ("author", "orig")):
        return "authorial"
    if any(k in ntype for k in ("ed", "comm")):
        return "editorial"
    return default_layer


class TeiXmlAdapter(BaseAdapter):
    adapter_name = "tei_xml"

    def resolve_xml_path(
        self, source: SourceConfig, scholar_dir: Path, file_path: Path | None = None
    ) -> Path:
        if file_path is not None:
            return Path(file_path)
        if source.local_path:
            p = Path(source.local_path)
            if not p.is_absolute():
                p = scholar_dir / p
            if p.exists():
                return p
            raise FileNotFoundError(f"Local TEI-XML file not found: {p}")

        if source.repo and source.file_glob:
            cache_root = scholar_dir.parent.parent / ".cache" / "repos"
            repo_slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", source.repo.rstrip("/").split("/")[-1])
            repo_dir = cache_root / repo_slug
            if not repo_dir.exists():
                cache_root.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [
                        "git",
                        "clone",
                        "--depth",
                        "1",
                        "--filter=blob:none",
                        "--sparse",
                        "--branch",
                        source.git_ref,
                        source.repo,
                        str(repo_dir),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            sparse_dir = str(Path(source.file_glob).parent)
            if sparse_dir and sparse_dir != ".":
                subprocess.run(
                    ["git", "-C", str(repo_dir), "sparse-checkout", "add", sparse_dir],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            matches = sorted(repo_dir.glob(source.file_glob))
            if matches:
                return matches[0]
            raise FileNotFoundError(f"No files matched glob '{source.file_glob}' in {repo_dir}")

        raise ValueError(f"Source '{source.work_id}' must specify local_path or repo+file_glob.")

    def parse(
        self,
        source: SourceConfig,
        manifest: ScholarManifest,
        scholar_dir: Path,
        *,
        file_path: Path | None = None,
    ) -> ParsedWorkBundle:
        xml_path = self.resolve_xml_path(source, scholar_dir, file_path=file_path)
        parser = etree.XMLParser(remove_comments=True, recover=True)
        tree = etree.parse(str(xml_path), parser)
        root = tree.getroot()

        work_id = source.work_id
        title_orig = source.title_orig or self._extract_title(root) or source.work_key
        work = WorkRecord(
            work_id=work_id,
            scholar_id=manifest.scholar_id,
            work_key=source.work_key,
            title_orig=title_orig,
            title_zh=source.title_zh,
            edition_id=source.edition_id,
            edition_tier=source.edition_tier,
            language=source.language,
            citation_scheme=source.citation_scheme or manifest.citation_scheme,
            source_type="tei_xml",
            source_uri=source.repo or str(xml_path),
            zotero_item_key=source.zotero_item_key,
            work_category=source.effective_work_category,
            work_priority=source.effective_work_priority,
            biblio_json=source.biblio.model_dump_json(exclude_none=True) if source.biblio else None,
        )

        # Detect DTS citeStructure metadata if present
        cite_levels = self._parse_cite_structures(root)

        body = root.find(".//tei:text/tei:body", NS)
        if body is None:
            body = root.find(".//body")
        if body is None:
            raise ValueError(f"No TEI <body> element found in {xml_path}")

        toc_nodes: list[TocNodeRecord] = []
        passages: list[PassageRecord] = []
        notes: list[NoteRecord] = []
        warnings: list[str] = []

        state: dict[str, Any] = {
            "current_anchor": None,
            "current_page": None,
            "passage_seq": 0,
            "toc_seq": 0,
            "note_seq": 0,
            "work_id": work_id,
            "language": source.language,
            "default_note_layer": source.default_note_layer,
            "extract_speaker_tags": source.tei_options.extract_speaker_tags,
            "opencc_profile": manifest.indexing.zh_opencc_profile,
            "cite_levels": cite_levels,
        }

        self._walk_container(
            body,
            parent_toc_id=None,
            level=0,
            toc_nodes=toc_nodes,
            passages=passages,
            notes=notes,
            state=state,
        )

        # Backfill ToC start_anchor and end_anchor from child passages
        passages_by_toc: dict[str, list[PassageRecord]] = {}
        for p in passages:
            if p.toc_node_id:
                passages_by_toc.setdefault(p.toc_node_id, []).append(p)
        for node in toc_nodes:
            ps = passages_by_toc.get(node.node_id, [])
            anchors = [p.canonical_anchor for p in ps if p.canonical_anchor]
            if anchors:
                node.start_anchor = anchors[0]
                node.end_anchor = anchors[-1]

        if not passages:
            warnings.append(f"No passages extracted from {xml_path.name}")

        return ParsedWorkBundle(
            work=work,
            toc_nodes=toc_nodes,
            passages=passages,
            notes=notes,
            warnings=warnings,
        )

    @staticmethod
    def _extract_title(root: etree._Element) -> str | None:
        el = root.find(".//tei:teiHeader//tei:titleStmt/tei:title", NS)
        if el is None:
            el = root.find(".//titleStmt/title")
        if el is not None and el.text:
            return _clean_ws("".join(el.itertext()))
        return None

    @staticmethod
    def _parse_cite_structures(root: etree._Element) -> list[str]:
        """Inspect TEI <refsDecl>/<citeStructure> (DTS TEI) to discover structural units."""
        units: list[str] = []
        for cs in root.findall(".//tei:citeStructure", NS) + root.findall(".//citeStructure"):
            unit = cs.get("unit")
            if unit and unit not in units:
                units.append(unit)
        return units

    def _walk_container(
        self,
        el: etree._Element,
        *,
        parent_toc_id: str | None,
        level: int,
        toc_nodes: list[TocNodeRecord],
        passages: list[PassageRecord],
        notes: list[NoteRecord],
        state: dict[str, Any],
    ) -> None:
        for child in el:
            tag = _local_name(child.tag)

            if tag == "milestone":
                self._update_milestone(child, state)
                continue

            if tag == "pb":
                self._update_pb(child, state)
                continue

            if tag == "div":
                div_type = (child.get("type") or "").lower()
                subtype = (child.get("subtype") or "").lower()
                div_n = child.get("n")
                # Determine if this div is a meaningful structural unit (textpart / edition / chapter / section)
                is_structural = div_type in ("textpart", "chapter", "book", "section") or bool(subtype)
                next_toc_id = parent_toc_id
                next_level = level
                if is_structural:
                    next_level = max(1, level + 1)
                    state["toc_seq"] += 1
                    toc_id = f"{state['work_id']}:toc:{state['toc_seq']}"
                    head_el = child.find("tei:head", NS)
                    if head_el is None:
                        head_el = child.find("head")
                    if head_el is not None:
                        title = _clean_ws("".join(head_el.itertext()))
                    else:
                        label_prefix = subtype.capitalize() if subtype else "Section"
                        title = f"{label_prefix} {div_n}".strip() if div_n else label_prefix

                    # If subtype is section/bekker/stephanus and has n, update current_anchor
                    if div_n and subtype in ("section", "stephanus", "bekker", "page"):
                        state["current_anchor"] = div_n.strip()

                    toc_nodes.append(
                        TocNodeRecord(
                            node_id=toc_id,
                            work_id=state["work_id"],
                            parent_id=parent_toc_id,
                            level=next_level,
                            seq_num=state["toc_seq"],
                            title=title,
                            start_anchor=state["current_anchor"],
                        )
                    )
                    next_toc_id = toc_id

                self._walk_container(
                    child,
                    parent_toc_id=next_toc_id,
                    level=next_level,
                    toc_nodes=toc_nodes,
                    passages=passages,
                    notes=notes,
                    state=state,
                )
                continue

            if tag in ("p", "said", "sp", "ab", "l", "lg"):
                self._extract_block_passages(
                    child,
                    toc_node_id=parent_toc_id,
                    passages=passages,
                    notes=notes,
                    state=state,
                )
                continue

            if tag == "note":
                # Standalone note outside paragraph
                self._append_note(child, passage_id=None, notes=notes, state=state)
                continue

    @staticmethod
    def _update_milestone(el: etree._Element, state: dict[str, Any]) -> None:
        unit = (el.get("unit") or "").lower()
        n = (el.get("n") or "").strip()
        if not n:
            return
        if unit in ("section", "stephanus", "bekker", "page", "card", "para", ""):
            state["current_anchor"] = n

    @staticmethod
    def _update_pb(el: etree._Element, state: dict[str, Any]) -> None:
        n = (el.get("n") or "").strip()
        if not n:
            return
        if n.isdigit():
            state["current_page"] = int(n)
        if state["current_anchor"] is None:
            state["current_anchor"] = n

    def _extract_block_passages(
        self,
        block_el: etree._Element,
        *,
        toc_node_id: str | None,
        passages: list[PassageRecord],
        notes: list[NoteRecord],
        state: dict[str, Any],
    ) -> None:
        """Split a paragraph/said block at internal <milestone> boundaries while stripping <note>."""
        speaker_prefix = ""
        if state["extract_speaker_tags"]:
            who = block_el.get("who")
            if who:
                speaker_prefix = f"{who.lstrip('#')}: "

        segments: list[dict[str, Any]] = [
            {
                "anchor": state["current_anchor"],
                "page": state["current_page"],
                "chunks": [speaker_prefix] if speaker_prefix else [],
                "note_els": [],
            }
        ]

        def _visit(node: etree._Element) -> None:
            if node.text:
                segments[-1]["chunks"].append(node.text)

            for child in node:
                ctag = _local_name(child.tag)
                if ctag == "note":
                    segments[-1]["note_els"].append(child)
                elif ctag == "milestone":
                    prev_anchor = state["current_anchor"]
                    self._update_milestone(child, state)
                    new_anchor = state["current_anchor"]
                    if new_anchor and new_anchor != prev_anchor:
                        # Start a new passage segment if current segment already has text
                        existing = _clean_ws("".join(segments[-1]["chunks"]))
                        if existing and existing != speaker_prefix.strip():
                            segments.append(
                                {
                                    "anchor": new_anchor,
                                    "page": state["current_page"],
                                    "chunks": [],
                                    "note_els": [],
                                }
                            )
                        else:
                            segments[-1]["anchor"] = new_anchor
                elif ctag == "pb":
                    self._update_pb(child, state)
                    segments[-1]["page"] = state["current_page"]
                elif ctag in ("label", "speaker"):
                    if state["extract_speaker_tags"]:
                        lbl = _clean_ws("".join(child.itertext()))
                        if lbl:
                            segments[-1]["chunks"].append(f"{lbl}: ")
                else:
                    _visit(child)

                if child.tail:
                    segments[-1]["chunks"].append(child.tail)

        _visit(block_el)

        tree_ref = block_el.getroottree()
        base_xpath = tree_ref.getpath(block_el) if tree_ref is not None else _local_name(block_el.tag)

        for idx, seg in enumerate(segments):
            text_raw = _clean_ws("".join(seg["chunks"]))
            if not text_raw:
                # Still persist any notes attached to an empty segment
                for nel in seg["note_els"]:
                    self._append_note(nel, passage_id=None, notes=notes, state=state)
                continue

            state["passage_seq"] += 1
            passage_id = f"{state['work_id']}:p:{state['passage_seq']:05d}"
            text_norm = normalize_text(
                text_raw,
                state["language"],
                opencc_profile=state["opencc_profile"],
                for_fts=True,
            )
            locator = f"{base_xpath}[seg={idx}]"
            passages.append(
                PassageRecord(
                    passage_id=passage_id,
                    work_id=state["work_id"],
                    toc_node_id=toc_node_id,
                    seq_num=state["passage_seq"],
                    canonical_anchor=seg["anchor"],
                    local_locator=locator,
                    page_num=seg["page"],
                    text_raw=text_raw,
                    text_norm=text_norm,
                    char_count=len(text_raw),
                )
            )
            for nel in seg["note_els"]:
                self._append_note(
                    nel,
                    passage_id=passage_id,
                    notes=notes,
                    state=state,
                    anchor_override=seg["anchor"],
                )

    def _append_note(
        self,
        note_el: etree._Element,
        *,
        passage_id: str | None,
        notes: list[NoteRecord],
        state: dict[str, Any],
        anchor_override: str | None = None,
    ) -> None:
        text_raw = _clean_ws("".join(note_el.itertext()))
        if not text_raw:
            return
        state["note_seq"] += 1
        note_id = f"{state['work_id']}:n:{state['note_seq']:05d}"
        layer = _detect_note_layer(note_el, state["default_note_layer"])
        marker = note_el.get("n") or note_el.get("xml:id") or str(state["note_seq"])
        text_norm = normalize_text(
            text_raw,
            state["language"],
            opencc_profile=state["opencc_profile"],
            for_fts=True,
        )
        notes.append(
            NoteRecord(
                note_id=note_id,
                work_id=state["work_id"],
                passage_id=passage_id,
                note_marker=marker,
                note_layer=layer,
                canonical_anchor=anchor_override or state["current_anchor"],
                page_num=state["current_page"],
                text_raw=text_raw,
                text_norm=text_norm,
            )
        )
