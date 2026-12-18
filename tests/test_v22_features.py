"""Unit tests for ScholarEngine v2.2 features:
- Deterministic academic citation formatter (short, Chicago, GB/T 7714)
- Lossless SQLite migration for pre-v2.2 works tables
- Core-first priority weighting & category/work_key filtering
- Interactive 4-layer primary-source verification drawer in `scholar render`
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import yaml
from typer.testing import CliRunner

from scholar_engine.cli import app
from scholar_engine.db.store import CorpusStore, PassageRecord, WorkRecord
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.retrieval.cross_search import search_across_scholars
from scholar_engine.retrieval.parallel import fetch_parallel
from scholar_engine.retrieval.search import search_corpus
from scholar_engine.verify.citation_formatter import format_citations


FIXTURES = Path(__file__).parent / "fixtures"
runner = CliRunner()


def test_citation_formatter_variants_and_fetch(tmp_path: Path) -> None:
    plato_cites = format_citations(
        "plato",
        "plato:euthyphro",
        "5d",
        title_orig="Εὐθύφρων",
        title_zh="游叙弗伦篇",
        edition_id="burnet-grc",
        citation_scheme="stephanus",
        language="grc",
    )
    assert plato_cites["short"] == "Plato, Euthyph. 5d"
    assert plato_cites["zh_humanities"] == "[古希腊] 柏拉图：《游叙弗伦篇》，5d。"
    assert plato_cites["chicago"] == "Plato, Εὐθύφρων, 5d."
    assert plato_cites["gbt7714"] == "柏拉图. 游叙弗伦篇[M]: 5d."
    assert "@book{" in plato_cites["bibtex"]
    assert "burnet-grc" not in plato_cites["chicago"]
    assert "burnet-grc" not in plato_cites["gbt7714"]

    kant_cites = format_citations(
        "kant",
        "kant:krv",
        "B232",
        title_orig="Kritik der reinen Vernunft",
        title_zh="纯粹理性批判",
        edition_id="aa-de",
        citation_scheme="aa",
        language="de",
        biblio={"place": "Riga", "publisher": "Johann Friedrich Hartknoch", "year": "1787"},
    )
    assert kant_cites["short"] == "Kant, KrV B232"
    assert kant_cites["zh_humanities"] == "[德] 康德：《纯粹理性批判》，Riga：Johann Friedrich Hartknoch，1787年，B232。"
    assert kant_cites["chicago"] == "Immanuel Kant, Kritik der reinen Vernunft (Riga: Johann Friedrich Hartknoch, 1787), B232."
    assert kant_cites["gbt7714"] == "康德. 纯粹理性批判[M]. Riga: Johann Friedrich Hartknoch, 1787: B232."
    assert "aa-de" not in kant_cites["chicago"]

    zh_cites = format_citations(
        "confucius",
        "confucius:analects",
        "1.1",
        title_orig="論語",
        title_zh="论语",
        edition_id="krp-lzh",
        citation_scheme="kanripo",
        language="lzh",
    )
    assert zh_cites["short"] == "《论语》1.1"
    assert zh_cites["zh_humanities"] == "孔子：《论语》，1.1。"
    assert zh_cites["gbt7714"] == "孔子. 论语[M]: 1.1."

    mozi_cites = format_citations(
        "mozi",
        "mozi:jing",
        "A1",
        title_orig="墨子·經上",
        title_zh="墨子·经上",
        edition_id="krp-lzh",
        citation_scheme="kanripo",
        language="lzh",
    )
    assert mozi_cites["short"] == "《墨子·经上》A1"
    assert mozi_cites["zh_humanities"] == "墨子：《墨子·经上》，A1。"
    assert mozi_cites["gbt7714"] == "墨子. 墨子·经上[M]: A1."

    russell_cites = format_citations(
        "russell",
        "russell:cause1913",
        "p. 1",
        title_orig="On the Notion of Cause",
        title_zh="论原因概念",
        edition_id="pas-13",
        citation_scheme="journal",
        language="en",
        biblio={
            "journal": "Proceedings of the Aristotelian Society",
            "volume": "13",
            "year": "1912–13",
            "pages": "1–26",
        },
    )
    assert russell_cites["short"] == "Russell 1912–13, p. 1"
    assert (
        russell_cites["zh_humanities"]
        == "[英] 伯特兰·罗素：《论原因概念》，载《Proceedings of the Aristotelian Society》1912–13年第13卷，p. 1。"
    )
    assert (
        russell_cites["chicago"]
        == 'Bertrand Russell, "On the Notion of Cause," Proceedings of the Aristotelian Society 13 (1912–13): 1.'
    )
    assert (
        russell_cites["gbt7714"]
        == "伯特兰·罗素. 论原因概念[J]. Proceedings of the Aristotelian Society, 1912–13, 13: 1."
    )
    assert "@article{" in russell_cites["bibtex"]
    assert "pas-13" not in russell_cites["chicago"]

    # Verify fetch_parallel attaches citations
    scholar_dir = tmp_path / "scholars" / "plato"
    scholar_dir.mkdir(parents=True)
    manifest = {
        "schema_version": "2.2",
        "scholar_id": "plato",
        "display_name": {"zh": "柏拉图", "orig": "Πλάτων", "en": "Plato"},
        "citation_scheme": "stephanus",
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
            }
        ],
    }
    (scholar_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    ingest_scholar("plato", base_dir=tmp_path)
    with CorpusStore(scholar_dir / "corpus.db") as store:
        fetched = fetch_parallel(store, "plato", "plato:euthyphro", "5d", all_editions=True)
        assert fetched["citations"]["short"] == "Plato, Euthyph. 5d"
        assert fetched["editions"][0]["citations"]["gbt7714"].startswith("柏拉图.")


def test_lossless_sqlite_migration_adds_work_hierarchy(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE works (
            work_id TEXT PRIMARY KEY,
            scholar_id TEXT NOT NULL,
            work_key TEXT NOT NULL,
            title_orig TEXT NOT NULL,
            title_zh TEXT,
            edition_id TEXT NOT NULL,
            edition_tier TEXT NOT NULL,
            language TEXT NOT NULL,
            citation_scheme TEXT NOT NULL,
            source_type TEXT NOT NULL,
            source_uri TEXT,
            zotero_item_key TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO works (
            work_id, scholar_id, work_key, title_orig, title_zh,
            edition_id, edition_tier, language, citation_scheme, source_type
        ) VALUES (
            'kant:krv:aa', 'kant', 'kant:krv', 'Kritik der reinen Vernunft', '纯粹理性批判',
            'aa', 'critical_open', 'de', 'aa', 'markdown'
        );
        """
    )
    conn.commit()
    conn.close()

    with CorpusStore(db_path) as store:
        works = store.list_works("kant:krv")
        assert len(works) == 1
        assert works[0]["work_category"] == "core_treatise"
        assert works[0]["work_priority"] == 100
        assert works[0]["biblio_json"] is None


def test_core_first_priority_and_category_filtering(tmp_path: Path) -> None:
    db_path = tmp_path / "scholars" / "kant" / "corpus.db"
    with CorpusStore(db_path) as store:
        core_work = WorkRecord(
            work_id="kant:krv:aa",
            scholar_id="kant",
            work_key="kant:krv",
            title_orig="Kritik der reinen Vernunft",
            title_zh="纯粹理性批判",
            edition_id="aa",
            edition_tier="critical_open",
            language="de",
            citation_scheme="aa",
            source_type="markdown",
            work_category="core_treatise",
            work_priority=100,
        )
        nachlass_work = WorkRecord(
            work_id="kant:reflexionen:aa17",
            scholar_id="kant",
            work_key="kant:reflexionen",
            title_orig="Reflexionen zur Metaphysik",
            title_zh="形而上学反思录",
            edition_id="aa17",
            edition_tier="critical_open",
            language="de",
            citation_scheme="aa",
            source_type="markdown",
            work_category="nachlass",
            work_priority=40,
        )
        store.upsert_work_bundle(
            nachlass_work,
            [],
            [
                PassageRecord(
                    passage_id="p_nachlass",
                    work_id="kant:reflexionen:aa17",
                    toc_node_id=None,
                    seq_num=1,
                    canonical_anchor="Refl 4000",
                    local_locator="line:1",
                    page_num=None,
                    text_raw="Kausalität ist hier eine kurze Notiz über Kausalität und Grund.",
                    text_norm="kausalitat ist hier eine kurze notiz uber kausalitat und grund",
                    char_count=63,
                )
            ],
            [],
        )
        store.upsert_work_bundle(
            core_work,
            [],
            [
                PassageRecord(
                    passage_id="p_core",
                    work_id="kant:krv:aa",
                    toc_node_id=None,
                    seq_num=1,
                    canonical_anchor="B232",
                    local_locator="line:1",
                    page_num=None,
                    text_raw="Alles, was geschieht, setzt etwas voraus, worauf es nach einer Regel folgt; Kausalität bestimmt Zeitfolge.",
                    text_norm="alles was geschieht setzt etwas voraus worauf es nach einer regel folgt kausalitat bestimmt zeitfolge",
                    char_count=104,
                )
            ],
            [],
        )

        # With core_first=True, core_treatise (B232) ranks ahead of nachlass even though nachlass repeats the term twice
        core_hits = search_corpus(store, "Kausalität", core_first=True, limit=5)
        assert len(core_hits) == 2
        assert core_hits[0]["work_key"] == "kant:krv"
        assert core_hits[0]["work_category"] == "core_treatise"

        # With core_first=False, pure BM25 prefers higher term density in nachlass
        raw_hits = search_corpus(store, "Kausalität", core_first=False, limit=5)
        assert raw_hits[0]["work_key"] == "kant:reflexionen"

        # Category filtering restricts to nachlass only
        filtered = search_corpus(store, "Kausalität", categories=["nachlass"], limit=5)
        assert len(filtered) == 1
        assert filtered[0]["work_key"] == "kant:reflexionen"

    # Cross-search CLI supports --category and --work-key
    res = runner.invoke(
        app,
        [
            "cross-search",
            "Kausalität",
            "--category",
            "core_treatise",
            "--work-key",
            "kant:krv",
            "--base-dir",
            str(tmp_path),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.stdout
    payload = json.loads(res.stdout)
    assert payload["total_hits"] == 1
    assert payload["hits"][0]["work_key"] == "kant:krv"


def test_render_html_embeds_interactive_drawer_and_no_abs_paths(tmp_path: Path) -> None:
    scholar_dir = tmp_path / "scholars" / "plato"
    scholar_dir.mkdir(parents=True)
    manifest = {
        "schema_version": "2.2",
        "scholar_id": "plato",
        "display_name": {"zh": "柏拉图", "orig": "Πλάτων", "en": "Plato"},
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
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    ingest_scholar("plato", base_dir=tmp_path)

    ledger = tmp_path / "vault" / "topics" / "piety" / "ledger.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(
        "---\n"
        "topic: piety\n"
        "question: 什么是虔敬？\n"
        "scholars: [plato]\n"
        "status: verified\n"
        "---\n\n"
        "# 研究问题：什么是虔敬？\n\n"
        "## 1. 立场\n\n"
        "柏拉图讨论 [@plato:euthyphro#5d] 与待查线索 [待核验: 后期对话]。\n",
        encoding="utf-8",
    )

    res = runner.invoke(app, ["render", str(ledger), "--base-dir", str(tmp_path), "--json"])
    assert res.exit_code == 0, res.stdout
    out_meta = json.loads(res.stdout)
    assert out_meta["embedded_source_count"] == 1
    assert out_meta["verified_anchor_badges"] == 1
    assert out_meta["pending_lead_badges"] == 1

    html_text = ledger.with_suffix(".html").read_text(encoding="utf-8")
    assert 'data-cite-ref="plato:euthyphro#5d"' in html_text
    assert "Plato, Euthyph. 5d ↗" in html_text
    assert 'data-pending-note="后期对话"' in html_text
    assert 'id="scholar-popover"' in html_text
    assert 'id="guide-toggle-btn"' in html_text
    assert 'id="source-drawer"' in html_text
    assert 'data-cite-style="zh_humanities"' in html_text
    assert 'data-cite-style="bibtex"' in html_text
    assert "scholar_engine_cite_style" in html_text
    # Ensure relative source path is used instead of absolute tmp_path
    assert "vault/topics/piety/ledger.md" in html_text
    assert str(tmp_path) not in html_text

    m = re.search(r'<script id="scholar-sources-data" type="application/json">(.*?)</script>', html_text, re.S)
    assert m is not None
    embedded = json.loads(m.group(1))
    entry = embedded["plato:euthyphro#5d"]
    assert entry["citations"]["short"] == "Plato, Euthyph. 5d"
    ed_ids = {ed["edition_id"] for ed in entry["editions"]}
    assert {"burnet-grc", "sample-zh"}.issubset(ed_ids)
    ed_map = {ed["edition_id"]: ed for ed in entry["editions"]}
    assert len(ed_map["burnet-grc"]["notes"]["apparatus"]) >= 1
    assert len(ed_map["sample-zh"]["notes"]["translator"]) >= 1
    assert ed_map["sample-zh"]["locator_uri"] == "zotero://select/library/items/PLATO001"
    # Regression guard for flex drawer vertical scrolling
    assert "min-height: 0;" in html_text
    assert "overscroll-behavior: contain;" in html_text
    assert "flex-shrink: 0;" in html_text


def test_doctor_command_reports_core_and_companions(tmp_path: Path) -> None:
    res = runner.invoke(app, ["doctor", "--base-dir", str(tmp_path), "--json"])
    assert res.exit_code == 0, res.stdout
    data = json.loads(res.stdout)

    core_ids = {item["id"] for item in data["core"]}
    assert {"python", "uv", "git"} == core_ids

    comp_map = {item["id"]: item for item in data["companions"]}
    assert {"obsidian", "zotero", "mineru_pdf", "semantic_vec"} == set(comp_map.keys())
    for item in comp_map.values():
        assert item["optional"] is True
        assert item["summary_zh"]
        assert item["summary_en"]
        assert item["setup_hint_zh"]
    assert comp_map["obsidian"]["vault_initialized"] is False

    # Creating vault/.obsidian marks vault_initialized as True
    (tmp_path / "vault" / ".obsidian").mkdir(parents=True)
    res2 = runner.invoke(app, ["doctor", "--base-dir", str(tmp_path), "--json"])
    assert res2.exit_code == 0
    comp_map2 = {item["id"]: item for item in json.loads(res2.stdout)["companions"]}
    assert comp_map2["obsidian"]["vault_initialized"] is True
