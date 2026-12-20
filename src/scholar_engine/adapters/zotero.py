"""Zotero 7 local HTTP API / zotero-cli integration and zotero:// deep-link builder."""

from __future__ import annotations

import html
import http.client
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scholar_engine.adapters.base import BaseAdapter, ParsedWorkBundle
from scholar_engine.config import BiblioMeta, ScholarManifest, SourceConfig
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


_HTML_BLOCK_TAG_RE = re.compile(r"</?(?:p|div|br|li|ul|ol|h[1-6]|tr|td|th|blockquote)\b[^>]*>", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_YEAR_RE = re.compile(r"\b(1[4-9]\d{2}|20\d{2})\b")
_ZOTERO_ERRORS = (OSError, http.client.HTTPException, RuntimeError, json.JSONDecodeError, ValueError)


def build_zotero_pdf_link(item_key: str, page_num: int | None = None) -> str:
    """Build a Zotero 7 PDF deep link opening directly to the exact page."""
    if page_num is not None:
        return f"zotero://open-pdf/library/items/{item_key}?page={page_num}"
    return f"zotero://select/library/items/{item_key}"


def _strip_html_note(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = _HTML_BLOCK_TAG_RE.sub(" ", raw_html)
    text = _HTML_TAG_RE.sub("", text)
    text = html.unescape(text)
    return _WS_RE.sub(" ", text).strip()


def _format_creator_name(creator: dict[str, Any]) -> str:
    if creator.get("name"):
        return str(creator["name"]).strip()
    first = str(creator.get("firstName") or "").strip()
    last = str(creator.get("lastName") or "").strip()
    return f"{first} {last}".strip()


def _extract_zotero_biblio(data: dict[str, Any]) -> BiblioMeta | None:
    creators = data.get("creators") or []
    authors = [_format_creator_name(c) for c in creators if c.get("creatorType", "author") == "author"]
    editors = [_format_creator_name(c) for c in creators if c.get("creatorType") == "editor"]
    translators = [_format_creator_name(c) for c in creators if c.get("creatorType") == "translator"]
    authors = [a for a in authors if a]
    editors = [e for e in editors if e]
    translators = [t for t in translators if t]

    raw_date = str(data.get("date") or "").strip()
    m_yr = _YEAR_RE.search(raw_date)
    year = m_yr.group(1) if m_yr else (raw_date or None)

    kwargs = {
        "author_en": ", ".join(authors) if authors else None,
        "editor": ", ".join(editors) if editors else None,
        "translator": ", ".join(translators) if translators else None,
        "title_orig": str(data.get("title") or "").strip() or None,
        "journal": str(data.get("publicationTitle") or "").strip() or None,
        "volume": str(data.get("volume") or "").strip() or None,
        "issue": str(data.get("issue") or "").strip() or None,
        "pages": str(data.get("pages") or "").strip() or None,
        "publisher": str(data.get("publisher") or "").strip() or None,
        "place": str(data.get("place") or "").strip() or None,
        "doi": str(data.get("DOI") or "").strip() or None,
        "year": year,
    }
    if not any(kwargs.values()):
        return None
    return BiblioMeta(**kwargs)


class ZoteroLocalClient:
    """Thin client for Zotero 7 local API (127.0.0.1:23119) with zotero-cli fallback."""

    def __init__(self, host: str = "127.0.0.1", port: int = 23119, timeout: float = 3.0) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout

    def _get_json_with_headers(self, path: str) -> tuple[Any, dict[str, str]]:
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            conn.request("GET", path, headers={"Accept": "application/json"})
            resp = conn.getresponse()
            if resp.status != 200:
                raise RuntimeError(f"Zotero local API returned HTTP {resp.status} for {path}")
            headers = {k.lower(): v for k, v in resp.getheaders()}
            payload = json.loads(resp.read().decode("utf-8"))
            return payload, headers
        finally:
            conn.close()

    def _get_json(self, path: str) -> Any:
        payload, _ = self._get_json_with_headers(path)
        return payload

    def _get_paginated(
        self,
        path: str,
        *,
        page_size: int = 100,
        max_items: int = 10000,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        start = 0
        sep = "&" if "?" in path else "?"
        while len(results) < max_items:
            paged_path = f"{path}{sep}start={start}&limit={page_size}"
            batch, headers = self._get_json_with_headers(paged_path)
            if not isinstance(batch, list) or not batch:
                break
            results.extend(batch)
            total_raw = headers.get("total-results")
            total_results: int | None = None
            if total_raw is not None:
                try:
                    total_results = int(total_raw)
                except ValueError:
                    total_results = None
            if total_results is not None and len(results) >= total_results:
                break
            if len(batch) < page_size:
                break
            start += len(batch)
        return results[:max_items]

    def is_available(self) -> bool:
        try:
            self._get_json("/api/users/0/collections?limit=1")
            return True
        except _ZOTERO_ERRORS:
            return False

    def list_collections(self) -> list[dict[str, Any]]:
        try:
            return self._get_paginated("/api/users/0/collections")
        except _ZOTERO_ERRORS:
            cli_bin = shutil.which("zotero-cli")
            if cli_bin:
                proc = subprocess.run(
                    [cli_bin, "collections", "--json"],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                return json.loads(proc.stdout)
            raise

    def fetch_collection_items(self, collection_name: str) -> list[dict[str, Any]]:
        collections = self.list_collections()
        target_key: str | None = None
        for col in collections:
            data = col.get("data", col)
            if str(data.get("name", "")).strip().lower() == collection_name.strip().lower():
                target_key = col.get("key") or data.get("key")
                break
        if not target_key:
            raise FileNotFoundError(f"Zotero collection not found: '{collection_name}'")
        return self._get_paginated(f"/api/users/0/collections/{target_key}/items")

    def fetch_item_children(self, item_key: str) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/users/0/items/{item_key}/children")


class ZoteroAdapter(BaseAdapter):
    adapter_name = "zotero"

    def parse(
        self,
        source: SourceConfig,
        manifest: ScholarManifest,
        scholar_dir: Path,
        *,
        file_path: Path | None = None,
    ) -> ParsedWorkBundle:
        items: list[dict[str, Any]]
        if file_path is not None and Path(file_path).exists():
            items = json.loads(Path(file_path).read_text(encoding="utf-8"))
            source_uri = str(file_path)
        elif source.local_path and (scholar_dir / source.local_path).exists():
            p = scholar_dir / source.local_path
            items = json.loads(p.read_text(encoding="utf-8"))
            source_uri = str(p)
        else:
            if not source.zotero_collection_name:
                raise ValueError(f"Zotero source '{source.work_id}' requires zotero_collection_name.")
            client = ZoteroLocalClient()
            if not client.is_available():
                raise FileNotFoundError(
                    f"Zotero 7 local API not reachable for collection '{source.zotero_collection_name}'."
                )
            items = client.fetch_collection_items(source.zotero_collection_name)
            source_uri = f"zotero://collection/{source.zotero_collection_name}"

        return self.parse_items(items, source, manifest, source_uri=source_uri)

    def parse_items(
        self,
        items: list[dict[str, Any]],
        source: SourceConfig,
        manifest: ScholarManifest,
        *,
        source_uri: str | None = None,
    ) -> ParsedWorkBundle:
        work_id = source.work_id
        initial_biblio = source.biblio.model_dump_json(exclude_none=True) if source.biblio else None
        work = WorkRecord(
            work_id=work_id,
            scholar_id=manifest.scholar_id,
            work_key=source.work_key,
            title_orig=source.title_orig or source.zotero_collection_name or source.work_key,
            title_zh=source.title_zh,
            edition_id=source.edition_id,
            edition_tier=source.edition_tier,
            language=source.language,
            citation_scheme=source.citation_scheme or "author-year-page",
            source_type="zotero",
            source_uri=source_uri,
            zotero_item_key=source.zotero_item_key,
            work_category=source.effective_work_category,
            work_priority=source.effective_work_priority,
            biblio_json=initial_biblio,
        )

        # Pass 1: partition parent bibliographic items vs child notes and PDF attachments
        primary_items: list[dict[str, Any]] = []
        child_notes_by_parent: dict[str, list[dict[str, Any]]] = {}
        child_pdfs_by_parent: dict[str, list[str]] = {}

        for item in items:
            data = item.get("data", item)
            item_type = str(data.get("itemType") or "")
            parent_key = str(data.get("parentItem") or "").strip()
            item_key = str(item.get("key") or data.get("key") or "").strip()

            if item_type == "note":
                if parent_key:
                    child_notes_by_parent.setdefault(parent_key, []).append(data)
                continue
            if item_type == "attachment":
                content_type = str(data.get("contentType") or "").lower()
                filename = str(data.get("filename") or data.get("title") or "").lower()
                is_pdf = content_type == "application/pdf" or filename.endswith(".pdf")
                if parent_key and item_key and is_pdf:
                    child_pdfs_by_parent.setdefault(parent_key, []).append(item_key)
                continue
            primary_items.append(item)

        toc_nodes: list[TocNodeRecord] = []
        passages: list[PassageRecord] = []
        notes: list[NoteRecord] = []

        seq = 0
        note_seq = 0
        for item in primary_items:
            data = item.get("data", item)
            item_key = str(item.get("key") or data.get("key") or "").strip()
            title = str(data.get("title") or "Untitled").strip()
            abstract = str(data.get("abstractNote") or "").strip()
            date = str(data.get("date") or "").strip()
            creators = data.get("creators") or []
            first_author = ""
            if creators:
                c0 = creators[0]
                first_author = str(c0.get("lastName") or c0.get("name") or "").strip()

            if work.biblio_json is None:
                extracted_bib = _extract_zotero_biblio(data)
                if extracted_bib is not None:
                    work.biblio_json = extracted_bib.model_dump_json(exclude_none=True)

            anchor = f"{first_author} {date}".strip() if (first_author or date) else item_key
            pdf_keys = child_pdfs_by_parent.get(item_key) or []
            if pdf_keys:
                local_locator = build_zotero_pdf_link(pdf_keys[0], page_num=1)
            elif item_key:
                local_locator = build_zotero_pdf_link(item_key)
            else:
                local_locator = f"item:{seq + 1}"

            seq += 1
            toc_id = f"{work_id}:toc:{seq}"
            toc_nodes.append(
                TocNodeRecord(
                    node_id=toc_id,
                    work_id=work_id,
                    parent_id=None,
                    level=1,
                    seq_num=seq,
                    title=title,
                    start_anchor=anchor,
                    end_anchor=anchor,
                )
            )

            body_text = f"{title}. {abstract}".strip() if abstract else title
            passage_id = f"{work_id}:p:{seq:05d}"
            passages.append(
                PassageRecord(
                    passage_id=passage_id,
                    work_id=work_id,
                    toc_node_id=toc_id,
                    seq_num=seq,
                    canonical_anchor=anchor,
                    local_locator=local_locator,
                    page_num=None,
                    text_raw=body_text,
                    text_norm=normalize_text(
                        body_text,
                        source.language,
                        opencc_profile=manifest.indexing.zh_opencc_profile,
                        for_fts=True,
                    ),
                    char_count=len(body_text),
                )
            )

            for child_note in child_notes_by_parent.get(item_key, []):
                note_text = _strip_html_note(str(child_note.get("note") or ""))
                if not note_text:
                    continue
                note_seq += 1
                note_key = str(child_note.get("key") or note_seq)
                notes.append(
                    NoteRecord(
                        note_id=f"{work_id}:n:{note_seq:05d}",
                        work_id=work_id,
                        passage_id=passage_id,
                        note_marker=note_key,
                        note_layer=source.default_note_layer or "editorial",
                        canonical_anchor=anchor,
                        page_num=None,
                        text_raw=note_text,
                        text_norm=normalize_text(
                            note_text,
                            source.language,
                            opencc_profile=manifest.indexing.zh_opencc_profile,
                            for_fts=True,
                        ),
                    )
                )

        return ParsedWorkBundle(
            work=work,
            toc_nodes=toc_nodes,
            passages=passages,
            notes=notes,
        )
