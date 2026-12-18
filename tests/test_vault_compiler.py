"""Tests for Milestone 4: End-to-end research -> verify -> compile into Obsidian vault (Smoke Test 4)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from scholar_engine.cli import app
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.pipeline.qa_gate import run_qa
from tests.test_parallel_fetch import _setup_plato_workspace


FIXTURES = Path(__file__).parent / "fixtures"
runner = CliRunner()


def test_compile_verified_draft_and_block_unverified(tmp_path: Path) -> None:
    root = _setup_plato_workspace(tmp_path)
    ingest_scholar("plato", base_dir=root)
    qa = run_qa("plato", base_dir=root)
    assert qa["status"] == "passed"

    # 1. Verified draft compiles cleanly into vault/concepts/euthyphro-dilemma.md
    res_ok = runner.invoke(
        app,
        [
            "compile",
            "plato",
            "--topic",
            "euthyphro-dilemma",
            "--from",
            str(FIXTURES / "draft_pass.md"),
            "--base-dir",
            str(root),
        ],
    )
    assert res_ok.exit_code == 0, res_ok.stdout
    out_file = root / "vault" / "concepts" / "euthyphro-dilemma.md"
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "verified: true" in content
    assert "[[plato]]" in content
    assert "[[plato-euthyphro]]" in content

    # 2. Unverified draft (bad anchor + tampered quote) is strictly blocked from entering vault/
    res_fail = runner.invoke(
        app,
        [
            "compile",
            "plato",
            "--topic",
            "bad-note",
            "--from",
            str(FIXTURES / "draft_fail.md"),
            "--base-dir",
            str(root),
        ],
    )
    assert res_fail.exit_code == 1
    assert not (root / "vault" / "concepts" / "bad-note.md").exists()
