"""Scholar workspace initialization and source discovery."""

from __future__ import annotations

import http.client
from pathlib import Path
from typing import Any

import yaml

from scholar_engine.config import load_yaml_file, resolve_scholar_dir


def _check_zotero_local_api(host: str = "127.0.0.1", port: int = 23119) -> bool:
    conn: http.client.HTTPConnection | None = None
    try:
        conn = http.client.HTTPConnection(host, port, timeout=1.0)
        conn.request("GET", "/api/users/0/collections?limit=1")
        resp = conn.getresponse()
        return resp.status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        if conn is not None:
            conn.close()


def init_scholar(
    scholar_id: str,
    base_dir: Path | None = None,
    *,
    force: bool = False,
) -> dict[str, Any]:
    """Initialize scholars/{scholar_id}/ workspace and draft manifest.yaml from registry."""
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    scholar_dir = resolve_scholar_dir(scholar_id, root)
    for sub in ("raw_drop", "parsed", "toc"):
        (scholar_dir / sub).mkdir(parents=True, exist_ok=True)

    registry_path = root / "registry" / "sources.yaml"
    registry = load_yaml_file(registry_path)
    tier1_sources = registry.get("tiers", {}).get("tier_1_git_open", [])

    matched_open_sources: list[dict[str, Any]] = []
    for entry in tier1_sources:
        scholars = [s.lower() for s in entry.get("scholars", [])]
        if scholar_id.lower() in scholars:
            matched_open_sources.append(entry)

    zotero_available = _check_zotero_local_api()
    manifest_path = scholar_dir / "manifest.yaml"
    created_manifest = False

    if not manifest_path.exists() or force:
        draft_manifest: dict[str, Any] = {
            "schema_version": "2.3",
            "scholar_id": scholar_id,
            "display_name": {
                "zh": scholar_id,
                "orig": scholar_id,
                "en": scholar_id.replace("_", " ").title(),
            },
            "primary_languages": matched_open_sources[0].get("languages", ["en"])
            if matched_open_sources
            else ["en"],
            "secondary_languages": ["zh"],
            "citation_scheme": "author-year-page",
            "citation_config": {
                "strip_whitespace": True,
                "lowercase": True,
                "fallback_section_granularity": True,
            },
            "term_glossary": [],
            "sources": [],
        }
        manifest_path.write_text(
            yaml.safe_dump(draft_manifest, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        created_manifest = True

    return {
        "scholar_id": scholar_id,
        "scholar_dir": str(scholar_dir),
        "manifest_path": str(manifest_path),
        "created_manifest": created_manifest,
        "matched_open_registries": [
            {"id": s["id"], "name": s["name"], "format": s["format"]} for s in matched_open_sources
        ],
        "zotero_local_api_available": zotero_available,
    }
