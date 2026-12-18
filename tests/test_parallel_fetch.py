"""Tests for parallel cross-edition fetch, FTS5 multilingual search, and QA gate."""

from __future__ import annotations

from pathlib import Path

import yaml

from scholar_engine.db.store import CorpusStore
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.pipeline.qa_gate import run_qa
from scholar_engine.retrieval.parallel import fetch_parallel
from scholar_engine.retrieval.search import search_corpus


FIXTURES = Path(__file__).parent / "fixtures"


def _setup_plato_workspace(tmp_path: Path) -> Path:
    scholar_dir = tmp_path / "scholars" / "plato"
    scholar_dir.mkdir(parents=True)
    manifest_data = {
        "schema_version": "2.1",
        "scholar_id": "plato",
        "display_name": {"zh": "柏拉图", "orig": "Πλάτων", "en": "Plato"},
        "primary_languages": ["grc"],
        "secondary_languages": ["zh"],
        "citation_scheme": "stephanus",
        "citation_config": {"fallback_section_granularity": True},
        "sources": [
            {
                "work_key": "plato:euthyphro",
                "title_orig": "Εὐθύφρων",
                "title_zh": "游叙弗伦篇",
                "edition_id": "burnet-grc",
                "edition_tier": "critical_open",
                "language": "grc",
                "adapter": "tei_xml",
                "local_path": str(FIXTURES / "euthyphro_grc.xml"),
                "default_note_layer": "apparatus",
            },
            {
                "work_key": "plato:euthyphro",
                "title_orig": "Εὐθύφρων",
                "title_zh": "游叙弗伦篇（中译样例）",
                "edition_id": "sample-zh",
                "edition_tier": "private_authoritative",
                "language": "zh",
                "adapter": "markdown_raw",
                "local_path": str(FIXTURES / "euthyphro_zh.md"),
                "zotero_item_key": "PLATO001",
                "default_note_layer": "translator",
            },
        ],
    }
    (scholar_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest_data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return tmp_path


def test_parallel_fetch_and_multilingual_search(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_res = ingest_scholar("plato", base_dir=root)
    assert len(ingest_res["ingested"]) == 2
    assert ingest_res["skipped"] == []

    qa_res = run_qa("plato", base_dir=root)
    assert qa_res["status"] == "passed"
    assert Path(qa_res["report_path"]).exists()

    db_path = root / "scholars" / "plato" / "corpus.db"
    with CorpusStore(db_path) as store:
        # 1. Parallel fetch with --all-editions on anchor 5d
        res = fetch_parallel(store, "plato", "plato:euthyphro", "5d", all_editions=True, window=1)
        assert res["edition_count"] == 2
        ed_map = {e["edition_id"]: e for e in res["editions"]}
        assert "burnet-grc" in ed_map and "sample-zh" in ed_map
        # Apparatus notes on Greek edition, translator notes on Chinese edition
        assert len(ed_map["burnet-grc"]["notes"]["apparatus"]) >= 1
        assert len(ed_map["sample-zh"]["notes"]["translator"]) >= 1
        assert ed_map["sample-zh"]["locator_uri"] == "zotero://select/library/items/PLATO001"

        # 2. Fallback granularity: querying "5d1" matches "5d"
        res_fallback = fetch_parallel(store, "plato", "plato:euthyphro", "5d1", all_editions=True)
        assert res_fallback["edition_count"] == 2

        # 3. FTS5 search in polytonic Greek without diacritics ("οσιον")
        grc_hits = search_corpus(store, "οσιον", mode="fts", language="grc")
        assert len(grc_hits) >= 1
        assert any(h["canonical_anchor"] == "5d" for h in grc_hits)

        # 4. FTS5 search in Chinese ("虔敬")
        zh_hits = search_corpus(store, "虔敬", mode="fts", language="zh")
        assert len(zh_hits) >= 1
        assert any(h["canonical_anchor"] == "10a" for h in zh_hits)
