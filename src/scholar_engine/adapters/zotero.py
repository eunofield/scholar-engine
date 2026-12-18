"""Zotero 7 local HTTP API / zotero-cli integration and zotero:// deep-link builder."""

from __future__ import annotations

import http.client
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scholar_engine.adapters.base import BaseAdapter, ParsedWorkBundle
from scholar_engine.config import ScholarManifest, SourceConfig
from scholar_engine.db.normalize import normalize_text
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


def build_zotero_pdf_link(item_key: str, page_num: int | None = None) -> str:
    """Build a Zotero 7 PDF deep link opening directly to the exact page."""
    if page_num is not None:
        return f"zotero://open-pdf/library/items/{item_key}?page={page_num}"
    return f"zotero://select/library/items/{item_key}"


class ZoteroLocalClient:
    """Thin client for Zotero 7 local API (127.0.0.1:23119) with zotero-cli fallback."""

    def __init__(self, host: str = "127.0.0.1", port: int = 23119, timeout: float = 3.0) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout

    def _get_json(self, path: str) -> Any:
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            conn.request("GET", path, headers={"Accept": "application/json"})
            resp = conn.getresponse()
            if resp.status != 200:
                raise RuntimeError(f"Zotero local API returned HTTP {resp.status} for {path}")
            return json.loads(resp.read().decode("utf-8"))
        finally:
            conn.close()

    def is_available(self) -> bool:
        try:
            self._get_json("/api/users/0/collections?limit=1")
            return True
        except Exception:
            return False

    def list_collections(self) -> list[dict[str, Any]]:
        try:
            return list(self._get_json("/api/users/0/collections"))
        except Exception:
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
        return list(self._get_json(f"/api/users/0/collections/{target_key}/items"))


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
            biblio_json=source.biblio.model_dump_json(exclude_none=True) if source.biblio else None,
        )

        toc_nodes: list[TocNodeRecord] = []
        passages: list[PassageRecord] = []
        notes: list[NoteRecord] = []

        seq = 0
        for item in items:
            data = item.get("data", item)
            item_type = str(data.get("itemType") or "")
            if item_type in ("attachment", "note"):
                continue

            item_key = str(item.get("key") or data.get("key") or "")
            title = str(data.get("title") or "Untitled").strip()
            abstract = str(data.get("abstractNote") or "").strip()
            date = str(data.get("date") or "").strip()
            creators = data.get("creators") or []
            first_author = ""
            if creators:
                c0 = creators[0]
                first_author = str(c0.get("lastName") or c0.get("name") or "").strip()

            anchor = f"{first_author} {date}".strip() if (first_author or date) else item_key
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
                    local_locator=build_zotero_pdf_link(item_key) if item_key else f"item:{seq}",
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

        return ParsedWorkBundle(
            work=work,
            toc_nodes=toc_nodes,
            passages=passages,
            notes=notes,
        )
