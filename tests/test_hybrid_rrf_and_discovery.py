"""Tests for Milestone 3: FTS5 zero-error fallback, Hybrid RRF cross-lingual retrieval, and PhilArchive OAI."""

from __future__ import annotations

from pathlib import Path

from scholar_engine.adapters.web_discovery import parse_oai_pmh_records
from scholar_engine.db.store import CorpusStore
from scholar_engine.db.vector import index_work_vectors
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.retrieval.search import rrf_fuse, search_corpus
from tests.test_parallel_fetch import _setup_plato_workspace


def _mock_multilingual_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic semantic mock mapping Chinese/Greek/English concepts onto shared axes."""
    vecs: list[list[float]] = []
    for t in texts:
        tl = t.lower()
        v0 = 1.0 if any(k in tl for k in ("虔敬", "ὅσιον", "οσιον", "piety", "ἰδέαν")) else 0.05
        v1 = 1.0 if any(k in tl for k in ("诉讼", "δίκη", "γραφή", "court", "柱廊")) else 0.05
        v2 = 1.0 if any(k in tl for k in ("诸神", "θεῶν", "φιλεῖται", "两难", "dilemma")) else 0.05
        vecs.append([v0, v1, v2])
    return vecs


def test_fts_runs_cleanly_without_vec_and_hybrid_rrf_cross_lingual(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)
    db_path = root / "scholars" / "plato" / "corpus.db"

    with CorpusStore(db_path) as store:
        # 1. Without vector index, hybrid degrades cleanly to FTS5 with zero errors
        fallback_hits = search_corpus(store, "虔敬", mode="hybrid", limit=5)
        assert len(fallback_hits) >= 1
        assert fallback_hits[0]["match_mode"] == "fts"

        # 2. Index vectors for the Greek edition only
        vec_count = index_work_vectors(
            store,
            "plato:euthyphro:burnet-grc",
            embed_fn=_mock_multilingual_embed,
            model_name="mock-multilingual",
        )
        assert vec_count == 5

        # 3. Cross-lingual query in Chinese retrieves Greek Euthyphro dilemma passage (10a)
        hits = search_corpus(
            store,
            "诸神所爱的两难问题",
            mode="hybrid",
            language="grc",
            limit=3,
            embed_fn=_mock_multilingual_embed,
        )
        assert len(hits) >= 1
        assert hits[0]["match_mode"] == "hybrid"
        assert hits[0]["canonical_anchor"] == "10a"
        assert hits[0]["language"] == "grc"

        # 4. Reproducibility check
        hits2 = search_corpus(
            store,
            "诸神所爱的两难问题",
            mode="hybrid",
            language="grc",
            limit=3,
            embed_fn=_mock_multilingual_embed,
        )
        assert [h["passage_id"] for h in hits] == [h["passage_id"] for h in hits2]


def test_rrf_fuse_prioritizes_shared_top_hits() -> None:
    fts = [{"passage_id": "p1"}, {"passage_id": "p2"}]
    vec = [{"passage_id": "p2", "vec_score": 0.99}, {"passage_id": "p3", "vec_score": 0.80}]
    fused = rrf_fuse(fts, vec, limit=3)
    assert fused[0]["passage_id"] == "p2"


def test_philarchive_oai_pmh_parser() -> None:
    sample_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <OAI-PMH>
      <ListRecords>
        <record>
          <header><identifier>oai:philarchive.org:FIN-TED</identifier></header>
          <metadata>
            <dc>
              <title>Causation and Grounding in Aristotle</title>
              <creator>Fine, Kit</creator>
              <date>2020</date>
              <description>An investigation of formal and final causes.</description>
              <identifier>philarchive:FIN-TED</identifier>
            </dc>
          </metadata>
        </record>
      </ListRecords>
    </OAI-PMH>
    """
    papers = parse_oai_pmh_records(sample_xml)
    assert len(papers) == 1
    assert papers[0].title == "Causation and Grounding in Aristotle"
    assert papers[0].creators == ["Fine, Kit"]
    assert papers[0].identifier == "oai:philarchive.org:FIN-TED"
    assert papers[0].edition_tier == "secondary_literature"
