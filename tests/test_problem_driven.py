"""Tests for Problem-Driven Research Extension (topic-init, cross-search, dual-track topic-verify)."""

from __future__ import annotations

from pathlib import Path

import yaml
from typer.testing import CliRunner

from scholar_engine.cli import app
from scholar_engine.pipeline.ingest import ingest_scholar
from tests.test_parallel_fetch import _setup_plato_workspace


FIXTURES = Path(__file__).parent / "fixtures"
runner = CliRunner()


def _add_aristotle_workspace(root: Path) -> None:
    scholar_dir = root / "scholars" / "aristotle"
    scholar_dir.mkdir(parents=True)
    manifest_data = {
        "schema_version": "2.1",
        "scholar_id": "aristotle",
        "display_name": {"zh": "亚里士多德", "orig": "Ἀριστοτέλης", "en": "Aristotle"},
        "primary_languages": ["grc"],
        "secondary_languages": ["zh"],
        "citation_scheme": "bekker",
        "citation_config": {"fallback_section_granularity": True},
        "sources": [
            {
                "work_key": "aristotle:metaphysics",
                "title_orig": "Τὰ μετὰ τὰ φυσικά",
                "title_zh": "形而上学",
                "edition_id": "sample-zh",
                "edition_tier": "private_authoritative",
                "language": "zh",
                "adapter": "mineru_pdf",
                "local_path": str(FIXTURES / "mineru_kant_sample.json"),
                "default_note_layer": "translator",
                "mineru_postproc": {
                    "margin_anchor_regex": r"\b(10\d{2}[ab]\d{1,2})\b",
                    "merge_cross_page_footnotes": True,
                },
            }
        ],
    }
    (scholar_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest_data, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    ingest_scholar("aristotle", base_dir=root)


def test_problem_driven_workflow_cross_search_and_dual_track_verify(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)
    _add_aristotle_workspace(root)

    # 1. Initialize a problem-driven Question Ledger
    res_init = runner.invoke(
        app,
        [
            "topic-init",
            "being-and-definition",
            "--question",
            "柏拉图与亚里士多德如何追问‘是什么’与普遍定义？",
            "--base-dir",
            str(root),
        ],
    )
    assert res_init.exit_code == 0, res_init.stdout
    ledger = root / "vault" / "topics" / "being-and-definition" / "ledger.md"
    assert ledger.exists()
    ledger_txt = ledger.read_text(encoding="utf-8")
    assert "[[plato]]" in ledger_txt and "[[aristotle]]" in ledger_txt

    # 2. Cross-scholar federated search hits both Plato and Aristotle
    res_search = runner.invoke(
        app,
        ["cross-search", "实体", "--base-dir", str(root), "--json"],
    )
    assert res_search.exit_code == 0
    assert "aristotle:metaphysics" in res_search.stdout

    # 3. Dual-track topic-verify: verifies quotes across BOTH scholars AND catalogs [待核验] leads
    draft = root / "vault" / "topics" / "being-and-definition" / "drafts" / "draft1.md"
    draft.write_text(
        "柏拉图追问普遍定义：「虔敬之所以为诸神所爱，是因为它是虔敬的」[@plato:euthyphro#10a]\n"
        "亚里士多德指出：「首要的存在就是“是什么”，它所指称的正是实体。」[@aristotle:metaphysics#1028a30]\n"
        "关于康德对范畴的改造，需后续补核《纯批》B106。[待核验: 康德《纯批》B106 范畴表原文]\n",
        encoding="utf-8",
    )
    res_verify = runner.invoke(
        app,
        ["topic-verify", str(draft), "--base-dir", str(root)],
    )
    assert res_verify.exit_code == 0, res_verify.stdout
    assert "2 PASS" in res_verify.stdout
    assert "Pending leads: 1" in res_verify.stdout
    assert "B106" in res_verify.stdout
