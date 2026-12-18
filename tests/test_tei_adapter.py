"""Tests for lxml TEI-XML adapter (milestone inheritance, note stripping, citeStructure)."""

from __future__ import annotations

from pathlib import Path

from scholar_engine.adapters.tei_xml import TeiXmlAdapter
from scholar_engine.config import DisplayName, ScholarManifest, SourceConfig


FIXTURES = Path(__file__).parent / "fixtures"


def _make_manifest() -> ScholarManifest:
    return ScholarManifest(
        scholar_id="plato",
        display_name=DisplayName(zh="柏拉图", orig="Πλάτων", en="Plato"),
        primary_languages=["grc"],
        citation_scheme="stephanus",
        sources=[
            SourceConfig(
                work_key="plato:euthyphro",
                edition_id="burnet-grc",
                edition_tier="critical_open",
                language="grc",
                adapter="tei_xml",
                local_path=str(FIXTURES / "euthyphro_grc.xml"),
                default_note_layer="apparatus",
            )
        ],
    )


def test_tei_xml_extracts_anchors_and_strips_notes() -> None:
    manifest = _make_manifest()
    adapter = TeiXmlAdapter()
    bundle = adapter.parse(manifest.sources[0], manifest, FIXTURES)

    assert bundle.work.work_id == "plato:euthyphro:burnet-grc"
    assert len(bundle.toc_nodes) == 3
    anchors = [p.canonical_anchor for p in bundle.passages]
    assert anchors == ["2a", "2b", "5d", "6a", "10a"]

    # Notes must be cleanly stripped from passages.text_raw
    for p in bundle.passages:
        assert "Stobaeus" not in p.text_raw
        assert "βασιλέως στοάν B T" not in p.text_raw
        assert "Euthyphro dilemma" not in p.text_raw

    # Notes must be stored with accurate note_layer and passage linkage
    assert len(bundle.notes) == 3
    layers = [n.note_layer for n in bundle.notes]
    assert layers == ["apparatus", "apparatus", "editorial"]
    assert all(n.passage_id is not None for n in bundle.notes)
    assert bundle.notes[0].canonical_anchor == "2a"
    assert bundle.notes[1].canonical_anchor == "5d"
    assert bundle.notes[2].canonical_anchor == "10a"


def test_tei_xml_diacritic_stripped_text_norm() -> None:
    manifest = _make_manifest()
    adapter = TeiXmlAdapter()
    bundle = adapter.parse(manifest.sources[0], manifest, FIXTURES)

    p5d = next(p for p in bundle.passages if p.canonical_anchor == "5d")
    assert "οσιον" in p5d.text_norm
    assert "ιδεαν" in p5d.text_norm
