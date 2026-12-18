"""Tests for offline academic HTML reader renderer (`scholar render`)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from scholar_engine.cli import app


runner = CliRunner()


def test_render_markdown_ledger_to_html(tmp_path: Path) -> None:
    md_file = tmp_path / "sample_ledger.md"
    md_file.write_text(
        "---\n"
        "topic: causality\n"
        "question: 什么是因果关系？\n"
        "scholars: [aristotle, kant]\n"
        "status: active\n"
        "---\n\n"
        "# 什么是因果关系\n\n"
        "## 1. 立场对照\n\n"
        "| 学者 | 立场 |\n"
        "| --- | --- |\n"
        "| 亚里士多德 | 四因说 [待核验: 物理学 194b] |\n"
        "| 柏拉图 | 理念 [@plato:euthyphro#5d] |\n\n"
        "关联：[[aristotle]]\n",
        encoding="utf-8",
    )

    res = runner.invoke(app, ["render", str(md_file)])
    assert res.exit_code == 0, res.stdout
    out_html = md_file.with_suffix(".html")
    assert out_html.exists()
    text = out_html.read_text(encoding="utf-8")
    assert "badge-pending" in text
    assert "badge-cite" in text
    assert "badge-wiki" in text
    assert "<table>" in text
    assert 'href="#sec-' in text
