"""Tests for deterministic quote and anchor verifier (PASS / WARN / FAIL)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from scholar_engine.cli import app
from scholar_engine.db.store import CorpusStore
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.verify.quote_verifier import verify_draft
from tests.test_parallel_fetch import _setup_plato_workspace


FIXTURES = Path(__file__).parent / "fixtures"
runner = CliRunner()


def test_verify_pass_and_fail_drafts(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)
    db_path = root / "scholars" / "plato" / "corpus.db"

    with CorpusStore(db_path) as store:
        pass_report = verify_draft(store, "plato", FIXTURES / "draft_pass.md")
        assert pass_report["ok"] is True
        assert pass_report["passed"] == 3
        assert pass_report["failed"] == 0

        fail_report = verify_draft(store, "plato", FIXTURES / "draft_fail.md")
        assert fail_report["ok"] is False
        assert fail_report["passed"] == 1
        assert fail_report["failed"] == 2
        statuses = [(i["anchor"], i["status"]) for i in fail_report["items"]]
        assert ("2b", "PASS") in statuses
        assert ("99z", "FAIL") in statuses
        assert ("10a", "FAIL") in statuses


def test_cli_verify_returns_nonzero_on_failure(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)

    res_ok = runner.invoke(
        app,
        ["verify", "plato", str(FIXTURES / "draft_pass.md"), "--base-dir", str(root)],
    )
    assert res_ok.exit_code == 0

    res_fail = runner.invoke(
        app,
        ["verify", "plato", str(FIXTURES / "draft_fail.md"), "--base-dir", str(root)],
    )
    assert res_fail.exit_code == 1
    assert "99z" in res_fail.stdout
    assert "10a" in res_fail.stdout
