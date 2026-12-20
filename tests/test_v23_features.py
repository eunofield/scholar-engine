"""Comprehensive tests for ScholarEngine v2.3 P0/P1/P2 hardening features."""

from __future__ import annotations

import json
import sys
import urllib.error
from pathlib import Path
from typing import Any
from unittest.mock import patch

import yaml

from scholar_engine.adapters.kanripo import KanripoAdapter
from scholar_engine.adapters.markdown_raw import MarkdownRawAdapter
from scholar_engine.adapters.mineru_pdf import parse_mineru_content_list
from scholar_engine.adapters.tei_xml import TeiXmlAdapter
from scholar_engine.adapters.web_discovery import (
    SepSearchClient,
    discover_secondary_literature,
    parse_sep_contents_html,
)
from scholar_engine.adapters.zotero import ZoteroAdapter, ZoteroLocalClient
from scholar_engine.config import (
    DisplayName,
    MineruPostprocConfig,
    ScholarManifest,
    SourceConfig,
    TermGlossaryEntry,
)
from scholar_engine.db.normalize import normalize_anchor, normalize_text
from scholar_engine.db.store import CorpusStore, PassageRecord, WorkRecord
from scholar_engine.db.vector import index_work_vectors, search_vectors
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.retrieval.cross_search import search_across_scholars
from scholar_engine.retrieval.search import expand_query_with_glossary, search_corpus
from scholar_engine.vault.topic import verify_topic_draft
from scholar_engine.verify.quote_verifier import extract_citations, verify_draft
from tests.test_parallel_fetch import _setup_plato_workspace


def test_opencc_traditional_simplified_cross_search(tmp_path: Path) -> None:
    assert normalize_text("實體", "zh", for_fts=False) == normalize_text("实体", "zh", for_fts=False)
    assert normalize_text("純粹理性批判", "zh", for_fts=False) == normalize_text(
        "纯粹理性批判", "zh", for_fts=False
    )

    scholar_dir = tmp_path / "scholars" / "mozi"
    raw_dir = scholar_dir / "raw_drop"
    raw_dir.mkdir(parents=True)
    (raw_dir / "jing_trad.md").write_text("# 墨子·經上\n\n【A1】實體與純粹理性之故，所得而後成也。\n", encoding="utf-8")
    manifest = {
        "schema_version": "2.3",
        "scholar_id": "mozi",
        "display_name": {"zh": "墨子", "orig": "墨子", "en": "Mozi"},
        "primary_languages": ["lzh"],
        "sources": [
            {
                "work_key": "mozi:jing",
                "edition_id": "trad-sample",
                "edition_tier": "critical_open",
                "language": "lzh",
                "adapter": "markdown_raw",
                "local_path": "raw_drop/jing_trad.md",
                "margin_anchor_regex": r"【([^】]+)】",
            }
        ],
    }
    (scholar_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    ingest_scholar("mozi", base_dir=tmp_path)

    with CorpusStore(scholar_dir / "corpus.db") as store:
        hits = search_corpus(store, "实体", limit=5)
        assert len(hits) == 1
        assert hits[0]["canonical_anchor"] == "A1"
        hits_trad = search_corpus(store, "純粹理性", limit=5)
        assert len(hits_trad) == 1


def test_anchor_normalization_kant_ab_ranges_and_aa() -> None:
    _, ab_keys = normalize_anchor("A192/B237-238")
    assert "a192" in ab_keys
    assert "b237" in ab_keys
    assert "b238" in ab_keys

    _, ab_spaced = normalize_anchor("A 192 / B 237")
    assert "a192" in ab_spaced
    assert "b237" in ab_spaced

    _, rng_keys = normalize_anchor("194b16–195b30")
    assert "194b16" in rng_keys
    assert "195b30" in rng_keys

    _, short_rng = normalize_anchor("194b23-26")
    assert "194b23" in short_rng
    assert "194b26" in short_rng

    _, aa1 = normalize_anchor("AA IV 421")
    _, aa2 = normalize_anchor("IV:421")
    _, aa3 = normalize_anchor("AA 4:421")
    assert set(aa1) & set(aa2) & set(aa3)
    assert "aa4:421" in aa1 and "iv:421" in aa1

    _, p1 = normalize_anchor("p. 1")
    _, p2 = normalize_anchor("p1")
    assert set(p1) & set(p2)

    _, krp = normalize_anchor("KR1h0004_001-1a:1")
    assert krp == ["kr1h0004_001-1a:1"]


def test_quote_verifier_parenthetical_anchor_only_and_short_guard(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)
    db_path = root / "scholars" / "plato" / "corpus.db"

    sample_md = "\n".join(
        [
            "「雅典人可不把这件事叫做私人诉讼，而是叫做公诉。」（见 [@plato:euthyphro#2b]）",
            '"τί φῂς εἶναι τὸ ὅσιον" (see [@plato:euthyphro#5d])',
            "此处仅作锚点索引：[@plato:euthyphro#10a]",
            "极短篡改：「正义即强权」[@plato:euthyphro#2b]",
            "极短准确：「雅典人」[@plato:euthyphro#2b]",
        ]
    )
    claims = extract_citations(sample_md)
    assert len(claims) == 5
    assert claims[0].quote == "雅典人可不把这件事叫做私人诉讼，而是叫做公诉。"
    assert claims[1].quote == "τί φῂς εἶναι τὸ ὅσιον"
    assert claims[2].quote is None
    assert claims[3].quote == "正义即强权"
    assert claims[4].quote == "雅典人"

    draft = tmp_path / "draft.md"
    draft.write_text(sample_md, encoding="utf-8")
    with CorpusStore(db_path) as store:
        report = verify_draft(store, "plato", draft)
    assert report["ok"] is False
    assert report["anchor_only"] == 1
    statuses = [item["status"] for item in report["items"]]
    assert statuses[0] == "PASS"
    assert statuses[1] == "PASS"
    assert statuses[2] == "ANCHOR_ONLY"
    assert report["items"][2]["score"] is None
    assert statuses[3] == "FAIL"
    assert statuses[4] == "PASS"


def test_multi_file_glob_kanripo_and_tei(tmp_path: Path) -> None:
    krp_dir = tmp_path / "krp"
    krp_dir.mkdir()
    (krp_dir / "KR001_001.txt").write_text(
        "#+TITLE: 測試經典\n* 卷一\n<pb:KR001_001-1a>\n道可道(古注一)\n",
        encoding="utf-8",
    )
    (krp_dir / "KR001_002.txt").write_text(
        "* 卷二\n<pb:KR001_002-1a>\n非常道(古注二)\n",
        encoding="utf-8",
    )
    krp_manifest = ScholarManifest(
        scholar_id="test_zh",
        display_name=DisplayName(zh="测试", orig="測試", en="Test"),
        sources=[
            SourceConfig(
                work_key="test_zh:classic",
                edition_id="krp",
                edition_tier="critical_open",
                language="lzh",
                adapter="kanripo",
                local_path=str(krp_dir / "KR001_*.txt"),
            )
        ],
    )
    krp_bundle = KanripoAdapter().parse(krp_manifest.sources[0], krp_manifest, tmp_path)
    assert len(krp_bundle.toc_nodes) == 2
    assert [p.seq_num for p in krp_bundle.passages] == [1, 2]
    assert len({p.passage_id for p in krp_bundle.passages}) == 2
    assert "KR001_001.txt:line:" in krp_bundle.passages[0].local_locator
    assert "KR001_002.txt:line:" in krp_bundle.passages[1].local_locator
    assert len(krp_bundle.notes) == 2

    tei_dir = tmp_path / "tei"
    tei_dir.mkdir()
    xml_tpl = """<?xml version="1.0" encoding="UTF-8"?>
    <TEI xmlns="http://www.tei-c.org/ns/1.0">
      <teiHeader><fileDesc><titleStmt><title>Test Work</title></titleStmt></fileDesc></teiHeader>
      <text><body><div type="book" n="{n}"><head>Book {n}</head>
        <p><milestone unit="section" n="{anc}"/>Passage text {n}.</p>
      </div></body></text>
    </TEI>"""
    (tei_dir / "vol1.xml").write_text(xml_tpl.format(n="1", anc="1a"), encoding="utf-8")
    (tei_dir / "vol2.xml").write_text(xml_tpl.format(n="2", anc="2a"), encoding="utf-8")
    tei_manifest = ScholarManifest(
        scholar_id="test_grc",
        display_name=DisplayName(zh="希腊测试", orig="Greek", en="Greek"),
        sources=[
            SourceConfig(
                work_key="test_grc:work",
                edition_id="tei",
                edition_tier="critical_open",
                language="grc",
                adapter="tei_xml",
                local_path=str(tei_dir / "vol*.xml"),
            )
        ],
    )
    tei_bundle = TeiXmlAdapter().parse(tei_manifest.sources[0], tei_manifest, tmp_path)
    assert len(tei_bundle.toc_nodes) == 2
    assert [p.canonical_anchor for p in tei_bundle.passages] == ["1a", "2a"]
    assert [p.seq_num for p in tei_bundle.passages] == [1, 2]
    assert tei_bundle.passages[0].local_locator.startswith("vol1.xml:")
    assert tei_bundle.passages[1].local_locator.startswith("vol2.xml:")


def test_sep_and_philarchive_discovery_mocked(tmp_path: Path) -> None:
    sample_html = b"""
    <html><body>
      <ul>
        <li><a href="entries/causation-counterfactual/">Counterfactual Theories of Causation</a> (Peter Menzies and Helen Beebee)</li>
        <li><a href="entries/causation-metaphysics/">The Metaphysics of Causation</a> (Jonathan Schaffer)</li>
        <li><a href="entries/causation-metaphysics/">Duplicate Link</a></li>
        <li><a href="entries/kant-hume-causality/">Kant and Hume on Causality</a> (Graciela De Pierris, Michael Friedman)</li>
      </ul>
    </body></html>
    """
    papers = parse_sep_contents_html(sample_html)
    assert len(papers) == 3
    assert papers[0].identifier == "sep:causation-counterfactual"
    assert papers[0].creators == ["Peter Menzies", "Helen Beebee"]
    assert papers[0].source == "sep_index"
    assert papers[0].edition_tier == "secondary_literature"
    assert papers[0].url == "https://plato.stanford.edu/entries/causation-counterfactual/"

    client = SepSearchClient(base_dir=tmp_path)
    with patch.object(client, "_fetch_contents_html", return_value=sample_html):
        hits = client.search("causation")
    assert len(hits) == 2

    with (
        patch(
            "scholar_engine.adapters.web_discovery.SepSearchClient.search",
            return_value=[{"source": "sep_index", "title": "The Metaphysics of Causation"}],
        ),
        patch(
            "scholar_engine.adapters.web_discovery.PhilArchiveOaiClient.list_records",
            side_effect=urllib.error.URLError("offline"),
        ),
    ):
        res = discover_secondary_literature("causation", source="all", base_dir=tmp_path)
    assert res["edition_tier"] == "secondary_literature"
    assert res["total_results"] == 1
    assert len(res["errors"]) == 1
    assert res["errors"][0]["source"] == "philarchive_oai"


def test_cross_scholar_rrf_scale_invariance(tmp_path: Path) -> None:
    small_db = tmp_path / "scholars" / "small" / "corpus.db"
    big_db = tmp_path / "scholars" / "big" / "corpus.db"

    with CorpusStore(small_db) as s_store:
        s_store.upsert_work_bundle(
            WorkRecord("small:w:ed", "small", "small:w", "Small", None, "ed", "critical_open", "en", "section", "markdown"),
            [],
            [
                PassageRecord("s1", "small:w:ed", None, 1, "1", "l:1", None, "causation causation causation", "causation causation causation", 29),
                PassageRecord("s2", "small:w:ed", None, 2, "2", "l:2", None, "other topic", "other topic", 11),
            ],
            [],
        )

    with CorpusStore(big_db) as b_store:
        passages = [
            PassageRecord(
                f"b{i}",
                "big:w:ed",
                None,
                i,
                str(i),
                f"l:{i}",
                None,
                "causation is central" if i == 1 else f"filler text passage number {i}",
                "causation is central" if i == 1 else f"filler text passage number {i}",
                25,
            )
            for i in range(1, 51)
        ]
        b_store.upsert_work_bundle(
            WorkRecord("big:w:ed", "big", "big:w", "Big", None, "ed", "critical_open", "en", "section", "markdown"),
            [],
            passages,
            [],
        )

    res = search_across_scholars("causation", base_dir=tmp_path, limit_per_scholar=3, total_limit=10)
    assert res["ranking_method"] == "cross_scholar_rrf"
    top_two = res["hits"][:2]
    assert {h["scholar_id"] for h in top_two} == {"small", "big"}
    assert all(h["scholar_rank"] == 1 for h in top_two)
    assert top_two[0]["cross_rrf_score"] == top_two[1]["cross_rrf_score"]


def test_term_glossary_query_expansion(tmp_path: Path) -> None:
    glossary = [
        TermGlossaryEntry(
            orig="αἴτιον",
            variants=["αἰτία"],
            translit="aition",
            en=["cause"],
            zh=["原因", "因果"],
        )
    ]
    extras = expand_query_with_glossary("原因", glossary)
    assert "αἴτιον" in extras
    assert "cause" in extras

    scholar_dir = tmp_path / "scholars" / "aristotle"
    raw_dir = scholar_dir / "raw_drop"
    raw_dir.mkdir(parents=True)
    (raw_dir / "phys.md").write_text(
        "# Physica\n\n【194b23】ἕνα μὲν οὖν τρόπον αἴτιον λέγεται τὸ ἐξ οὗ γίγνεταί τι.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": "2.3",
        "scholar_id": "aristotle",
        "display_name": {"zh": "亚里士多德", "orig": "Ἀριστοτέλης", "en": "Aristotle"},
        "primary_languages": ["grc"],
        "term_glossary": [g.model_dump() for g in glossary],
        "sources": [
            {
                "work_key": "aristotle:phys",
                "edition_id": "bekker-grc",
                "edition_tier": "critical_open",
                "language": "grc",
                "adapter": "markdown_raw",
                "local_path": "raw_drop/phys.md",
                "margin_anchor_regex": r"【([^】]+)】",
            }
        ],
    }
    (scholar_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    ingest_scholar("aristotle", base_dir=tmp_path)

    with CorpusStore(scholar_dir / "corpus.db") as store:
        assert search_corpus(store, "原因", expand_terms=False, glossary=glossary) == []
        hits = search_corpus(store, "原因", expand_terms=True, glossary=glossary)
        assert len(hits) == 1
        assert hits[0]["canonical_anchor"] == "194b23"


def test_vector_search_sqlite_vec_and_fallback(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)
    db_path = root / "scholars" / "plato" / "corpus.db"

    def _embed(texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for t in texts:
            out.append([1.0, 0.0, 0.0] if ("ὅσιον" in t or "虔敬" in t) else [0.1, 0.9, 0.0])
        return out

    # 1. Pure-Python fallback when sqlite-vec cannot be loaded
    with (
        patch("scholar_engine.db.vector._try_load_sqlite_vec", return_value=False),
        CorpusStore(db_path) as store,
    ):
        cnt = index_work_vectors(store, "plato:euthyphro:burnet-grc", embed_fn=_embed)
        assert cnt == 5
        hits = search_vectors(store, "虔敬", embed_fn=_embed, limit=3)
        assert len(hits) == 3
        assert hits[0]["vec_backend"] == "python_cosine"

    # 2. If sqlite_vec is installed in this environment, verify real vec0 + vec_distance_cosine path
    try:
        import sqlite_vec  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        return

    with CorpusStore(db_path) as store:
        cnt = index_work_vectors(store, "plato:euthyphro:burnet-grc", embed_fn=_embed)
        assert cnt == 5
        hits_knn = search_vectors(store, "虔敬", embed_fn=_embed, limit=3)
        assert len(hits_knn) == 3
        assert hits_knn[0]["vec_backend"] == "sqlite_vec_knn"
        hits_filtered = search_vectors(store, "虔敬", embed_fn=_embed, language="grc", limit=3)
        assert len(hits_filtered) == 3
        assert hits_filtered[0]["vec_backend"] == "sqlite_vec_cosine"


def test_zotero_pagination_biblio_notes_and_pdf_attachment() -> None:
    client = ZoteroLocalClient()
    pages: dict[str, tuple[Any, dict[str, str]]] = {
        "/api/users/0/collections/COL1/items?start=0&limit=2": (
            [{"key": "K1"}, {"key": "K2"}],
            {"total-results": "3"},
        ),
        "/api/users/0/collections/COL1/items?start=2&limit=2": (
            [{"key": "K3"}],
            {"total-results": "3"},
        ),
    }

    def _mock_get(path: str) -> tuple[Any, dict[str, str]]:
        return pages[path]

    with patch.object(client, "_get_json_with_headers", side_effect=_mock_get):
        all_items = client._get_paginated("/api/users/0/collections/COL1/items", page_size=2)
    assert [x["key"] for x in all_items] == ["K1", "K2", "K3"]

    manifest = ScholarManifest(
        scholar_id="lewis",
        display_name=DisplayName(zh="大卫·刘易斯", orig="David Lewis", en="David Lewis"),
        sources=[],
    )
    src = SourceConfig(
        work_key="lewis:causation1973",
        edition_id="zotero",
        edition_tier="secondary_literature",
        language="en",
        adapter="zotero",
        zotero_collection_name="Causation",
        default_note_layer="editorial",
    )
    items = [
        {
            "key": "PAR001",
            "data": {
                "itemType": "journalArticle",
                "title": "Causation",
                "date": "1973",
                "publicationTitle": "Journal of Philosophy",
                "volume": "70",
                "pages": "556-567",
                "DOI": "10.2307/2025310",
                "creators": [{"creatorType": "author", "firstName": "David", "lastName": "Lewis"}],
                "abstractNote": "Counterfactual analysis of causation.",
            },
        },
        {
            "key": "NOTE01",
            "data": {
                "itemType": "note",
                "parentItem": "PAR001",
                "note": "<p>Key distinction: <b>dependence</b> vs. <i>influence</i>.</p>",
            },
        },
        {
            "key": "PDF001",
            "data": {
                "itemType": "attachment",
                "parentItem": "PAR001",
                "contentType": "application/pdf",
                "filename": "lewis_1973.pdf",
            },
        },
    ]
    bundle = ZoteroAdapter().parse_items(items, src, manifest)
    assert bundle.work.biblio_json is not None
    bib = json.loads(bundle.work.biblio_json)
    assert bib["journal"] == "Journal of Philosophy"
    assert bib["volume"] == "70"
    assert bib["year"] == "1973"
    assert bib["doi"] == "10.2307/2025310"
    assert bundle.passages[0].local_locator == "zotero://open-pdf/library/items/PDF001?page=1"
    assert len(bundle.notes) == 1
    assert bundle.notes[0].text_raw == "Key distinction: dependence vs. influence."


def test_parser_edge_cases_tei_mineru_markdown_and_topic(tmp_path: Path) -> None:
    # 1. TEI: xml:id Clark attr, no duplicate speaker prefix, verse <l n="..."> anchors
    tei_xml = tmp_path / "drama.xml"
    tei_xml.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <TEI xmlns="http://www.tei-c.org/ns/1.0">
          <teiHeader>
            <fileDesc><titleStmt><title>Drama</title></titleStmt></fileDesc>
            <encodingDesc><refsDecl><citeStructure unit="line" match="//tei:l" use="@n"/></refsDecl></encodingDesc>
          </teiHeader>
          <text><body>
            <div type="scene" n="1"><head>Scene 1</head>
              <sp who="#Socrates"><speaker>Socrates</speaker><p>Hello!<note xml:id="n_soc" type="apparatus">MS var.</note></p></sp>
              <lg><l n="10">First verse line.</l><l n="11">Second verse line.</l></lg>
            </div>
          </body></text>
        </TEI>""",
        encoding="utf-8",
    )
    tei_manifest = ScholarManifest(
        scholar_id="drama",
        display_name=DisplayName(zh="戏剧", orig="Drama", en="Drama"),
        sources=[
            SourceConfig(
                work_key="drama:play",
                edition_id="tei",
                edition_tier="critical_open",
                language="en",
                adapter="tei_xml",
                local_path=str(tei_xml),
            )
        ],
    )
    tei_bundle = TeiXmlAdapter().parse(tei_manifest.sources[0], tei_manifest, tmp_path)
    assert tei_bundle.passages[0].text_raw.count("Socrates:") == 1
    assert tei_bundle.notes[0].note_marker == "n_soc"
    assert [p.canonical_anchor for p in tei_bundle.passages[1:]] == ["10", "11"]

    # 2. MinerU: normal-font numbered list at bottom NOT footnote; journal fallback; non-capturing regex; hyphen join
    mineru_manifest = ScholarManifest(
        scholar_id="paper",
        display_name=DisplayName(zh="论文", orig="Paper", en="Paper"),
        citation_scheme="journal",
        sources=[
            SourceConfig(
                work_key="paper:j",
                edition_id="pdf",
                edition_tier="private_authoritative",
                language="en",
                adapter="mineru_pdf",
                mineru_postproc=MineruPostprocConfig(margin_anchor_regex=r"§\d+"),
            )
        ],
    )
    blocks = [
        {"type": "text", "text": "The philo-\nsophy of §1 causation.", "page_idx": 0, "bbox": [50, 100, 500, 200], "font_size": 11.0},
        {"type": "text", "text": "1. This is a normal body numbered list item.", "page_idx": 0, "bbox": [50, 820, 500, 900], "font_size": 11.0},
    ]
    m_bundle = parse_mineru_content_list(blocks, mineru_manifest.sources[0], mineru_manifest)
    assert len(m_bundle.notes) == 0
    assert len(m_bundle.passages) == 2
    assert "philosophy" in m_bundle.passages[0].text_raw
    assert m_bundle.passages[0].canonical_anchor == "§1"

    journal_src = SourceConfig(
        work_key="paper:j2",
        edition_id="pdf",
        edition_tier="private_authoritative",
        language="en",
        adapter="mineru_pdf",
        citation_scheme="journal",
    )
    j_bundle = parse_mineru_content_list(
        [{"type": "text", "text": "Opening claim.", "page_idx": 2}],
        journal_src,
        mineru_manifest,
    )
    assert j_bundle.passages[0].canonical_anchor == "p.3"

    # 3. Markdown: CJK soft wrap has no ASCII space, multi-anchor paragraph splits cleanly
    md_file = tmp_path / "zh_multi.md"
    md_file.write_text(
        "# 篇一\n\n第一行中文\n第二行中文。\n\n【5a】前段引文[^1] 【5b】后段引文[^2]\n\n[^1]: 注一\n[^2]: 注二\n",
        encoding="utf-8",
    )
    md_manifest = ScholarManifest(
        scholar_id="mdtest",
        display_name=DisplayName(zh="测试", orig="测试", en="Test"),
        sources=[
            SourceConfig(
                work_key="mdtest:w",
                edition_id="md",
                edition_tier="critical_open",
                language="zh",
                adapter="markdown_raw",
                local_path=str(md_file),
                margin_anchor_regex=r"【([^】]+)】",
            )
        ],
    )
    md_bundle = MarkdownRawAdapter().parse(md_manifest.sources[0], md_manifest, tmp_path)
    assert "第一行中文第二行中文。" in md_bundle.passages[0].text_raw
    assert [p.canonical_anchor for p in md_bundle.passages[1:]] == ["5a", "5b"]
    assert md_bundle.notes[0].canonical_anchor == "5a"
    assert md_bundle.notes[1].canonical_anchor == "5b"

    # 4. Topic verifier ignores [待核验: ...] inside inline code and fenced code blocks
    draft = tmp_path / "topic_draft.md"
    draft.write_text(
        "示例说明：请勿统计行内代码 `[待核验: 代码示例]`。\n\n"
        "```markdown\n[待核验: 代码块示例]\n```\n\n"
        "真正待查线索：[待核验: 真实的论文线索]\n",
        encoding="utf-8",
    )
    tv = verify_topic_draft(draft, base_dir=tmp_path)
    assert tv["pending_verification_count"] == 1
    assert tv["pending_leads"][0]["note"] == "真实的论文线索"
    assert sys.version_info >= (3, 11)
