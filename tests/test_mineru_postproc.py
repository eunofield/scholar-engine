"""Tests for Milestone 2: MinerU humanities post-processing, KRP adapter, and Zotero deep links."""

from __future__ import annotations

from pathlib import Path

from scholar_engine.adapters.kanripo import KanripoAdapter
from scholar_engine.adapters.mineru_pdf import MineruPdfAdapter
from scholar_engine.adapters.zotero import ZoteroAdapter, build_zotero_pdf_link
from scholar_engine.config import (
    CitationConfig,
    DisplayName,
    MineruPostprocConfig,
    ScholarManifest,
    SourceConfig,
)
from scholar_engine.db.store import CorpusStore


FIXTURES = Path(__file__).parent / "fixtures"


def test_mineru_postproc_footnotes_cross_page_merge_and_anchors(tmp_path: Path) -> None:
    manifest = ScholarManifest(
        scholar_id="aristotle",
        display_name=DisplayName(zh="亚里士多德", orig="Ἀριστοτέλης", en="Aristotle"),
        primary_languages=["grc"],
        secondary_languages=["zh"],
        citation_scheme="bekker",
        citation_config=CitationConfig(fallback_section_granularity=True),
        sources=[
            SourceConfig(
                work_key="aristotle:metaphysics",
                title_orig="Τὰ μετὰ τὰ φυσικά",
                title_zh="形而上学",
                edition_id="sample-zh",
                edition_tier="private_authoritative",
                language="zh",
                adapter="mineru_pdf",
                local_path=str(FIXTURES / "mineru_kant_sample.json"),
                zotero_item_key="ABCD1234",
                default_note_layer="translator",
                mineru_postproc=MineruPostprocConfig(
                    margin_anchor_regex=r"\b(10\d{2}[ab]\d{1,2})\b",
                    merge_cross_page_footnotes=True,
                ),
            )
        ],
    )

    adapter = MineruPdfAdapter()
    bundle = adapter.parse(manifest.sources[0], manifest, tmp_path)

    # 1. Header ignored, ToC extracted, 3 body passages with Bekker anchors
    assert len(bundle.toc_nodes) == 1
    assert bundle.toc_nodes[0].title == "第七卷（Z卷）"
    assert [p.canonical_anchor for p in bundle.passages] == ["1028a10", "1028a15", "1028a30"]

    # 2. Zero footnote leakage in passages
    for p in bundle.passages:
        assert "译者注" not in p.text_raw
        assert "吴寿彭" not in p.text_raw

    # 3. Cross-page footnote merged cleanly (3 raw footnote blocks -> 2 logical notes)
    assert len(bundle.notes) == 2
    assert "构成本卷核心" in bundle.notes[0].text_raw
    assert "第一实体与第二实体的区分" in bundle.notes[0].text_raw
    assert bundle.notes[1].note_layer == "translator"
    assert "吴寿彭" in bundle.notes[1].text_raw

    # 4. Persisted to SQLite IR with anchor_map and zotero://open-pdf/...?page=42 deep link
    db_path = tmp_path / "corpus.db"
    with CorpusStore(db_path) as store:
        store.upsert_work_bundle(
            bundle.work,
            bundle.toc_nodes,
            bundle.passages,
            bundle.notes,
            fallback_section_granularity=True,
        )
        res = store.fetch_anchor_passages("aristotle", "aristotle:metaphysics", "1028a10")
        assert len(res) == 1
        assert res[0]["locator_uri"] == "zotero://open-pdf/library/items/ABCD1234?page=42"
        # Fallback granularity: 1028a also resolves
        res_fb = store.fetch_anchor_passages("aristotle", "aristotle:metaphysics", "1028a")
        assert len(res_fb) == 1


def test_kanripo_adapter_extracts_pb_anchors_and_interlinear_notes(tmp_path: Path) -> None:
    manifest = ScholarManifest(
        scholar_id="confucius",
        display_name=DisplayName(zh="孔子", orig="孔子", en="Confucius"),
        primary_languages=["lzh"],
        citation_scheme="krp",
        sources=[
            SourceConfig(
                work_key="confucius:analects",
                edition_id="krp-sbby",
                edition_tier="critical_open",
                language="lzh",
                adapter="kanripo",
                local_path=str(FIXTURES / "krp_analects_sample.txt"),
                default_note_layer="editorial",
            )
        ],
    )
    bundle = KanripoAdapter().parse(manifest.sources[0], manifest, tmp_path)
    assert bundle.work.title_orig == "論語集解"
    assert len(bundle.toc_nodes) == 1
    assert bundle.toc_nodes[0].title == "學而第一"
    assert [p.canonical_anchor for p in bundle.passages] == [
        "KR1h0004_001-1a:1",
        "KR1h0004_001-1a:2",
        "KR1h0004_001-1a:3",
    ]
    # Interlinear commentary stripped from passages and stored in notes
    assert "馬曰" not in bundle.passages[0].text_raw
    assert len(bundle.notes) == 3
    assert "馬曰" in bundle.notes[0].text_raw


def test_zotero_adapter_and_deep_link() -> None:
    assert build_zotero_pdf_link("8X9K2M1P", 42) == "zotero://open-pdf/library/items/8X9K2M1P?page=42"
    manifest = ScholarManifest(
        scholar_id="plato",
        display_name=DisplayName(zh="柏拉图", orig="Πλάτων", en="Plato"),
        sources=[],
    )
    src = SourceConfig(
        work_key="plato:secondary_zotero",
        edition_id="zotero-collection",
        edition_tier="secondary_literature",
        language="en",
        adapter="zotero",
        zotero_collection_name="Plato - Secondary",
        default_note_layer="authorial",
    )
    sample_items = [
        {
            "key": "ZOT0001A",
            "data": {
                "itemType": "journalArticle",
                "title": "The Euthyphro Dilemma Revisited",
                "date": "2021",
                "creators": [{"lastName": "Fine"}],
                "abstractNote": "An analysis of piety and divine command in Plato's Euthyphro.",
            },
        }
    ]
    bundle = ZoteroAdapter().parse_items(sample_items, src, manifest)
    assert len(bundle.passages) == 1
    assert bundle.passages[0].canonical_anchor == "Fine 2021"
    assert bundle.passages[0].local_locator == "zotero://select/library/items/ZOT0001A"
