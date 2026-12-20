"""End-to-end CLI tests covering presets, Kant A/B fetch, glossary expand, qa, topic-verify, discover, and build_demo."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from scholar_engine.cli import app


REPO_ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()


def test_cli_preset_install_and_full_causality_e2e(tmp_path: Path) -> None:
    # 1. List presets
    res_list = runner.invoke(app, ["preset", "list", "--json"])
    assert res_list.exit_code == 0, res_list.stdout
    presets = json.loads(res_list.stdout)["presets"]
    preset_ids = {p["id"] for p in presets}
    assert {"causality-starter", "plato-euthyphro-starter", "kant-krv-second-analogy"} <= preset_ids

    # 2. Install causality-starter into isolated tmp_path
    res_install = runner.invoke(
        app,
        ["preset", "install", "causality-starter", "--base-dir", str(tmp_path), "--json"],
    )
    assert res_install.exit_code == 0, res_install.stdout
    install_data = json.loads(res_install.stdout)
    assert set(install_data["scholars_installed"]) == {"aristotle", "mozi", "hume", "kant", "russell"}

    # Ensure no absolute user paths leaked into generated manifest.yaml
    kant_manifest_txt = (tmp_path / "scholars" / "kant" / "manifest.yaml").read_text(encoding="utf-8")
    assert "raw_drop/kant_krv_de.md" in kant_manifest_txt
    assert str(tmp_path) not in kant_manifest_txt

    # 3. ToC check
    res_toc = runner.invoke(app, ["toc", "kant", "--base-dir", str(tmp_path), "--json"])
    assert res_toc.exit_code == 0, res_toc.stdout
    toc_nodes = json.loads(res_toc.stdout)["nodes"]
    assert len(toc_nodes) >= 1

    # 4. Compound Kant A/B anchor fetch: A192 hits A192/B237!
    res_fetch = runner.invoke(
        app,
        [
            "fetch",
            "kant",
            "--work-key",
            "kant:krv",
            "--anchor",
            "A192",
            "--all-editions",
            "--base-dir",
            str(tmp_path),
            "--json",
        ],
    )
    assert res_fetch.exit_code == 0, res_fetch.stdout
    fetched = json.loads(res_fetch.stdout)
    assert fetched["edition_count"] == 2
    assert any("Hauses" in p["text_raw"] for p in fetched["editions"][0]["passages"])

    # 5. Term-glossary query expansion: Chinese "原因" hits Greek αἴτιον
    res_search = runner.invoke(
        app,
        [
            "search",
            "aristotle",
            "原因",
            "--expand-terms",
            "--base-dir",
            str(tmp_path),
            "--json",
        ],
    )
    assert res_search.exit_code == 0, res_search.stdout
    search_data = json.loads(res_search.stdout)
    assert "αἴτιον" in search_data["expanded_terms"]
    assert any(h["work_key"] == "aristotle:phys" for h in search_data["hits"])

    # 6. QA gate
    res_qa = runner.invoke(app, ["qa", "kant", "--base-dir", str(tmp_path), "--json"])
    assert res_qa.exit_code == 0, res_qa.stdout
    qa_data = json.loads(res_qa.stdout)
    assert qa_data["status"] == "passed"

    # 7. Topic-verify real repository causality ledger against installed preset DBs
    ledger_dst = tmp_path / "vault" / "topics" / "what-is-causality" / "ledger.md"
    ledger_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO_ROOT / "vault" / "topics" / "what-is-causality" / "ledger.md", ledger_dst)
    res_tv = runner.invoke(
        app,
        ["topic-verify", str(ledger_dst), "--base-dir", str(tmp_path), "--json"],
    )
    assert res_tv.exit_code == 0, res_tv.stdout
    tv_data = json.loads(res_tv.stdout)
    assert tv_data["ok"] is True
    assert tv_data["failed"] == 0
    assert tv_data["anchor_only"] >= 7
    assert tv_data["pending_verification_count"] == 5


def test_cli_discover_mocked_and_build_demo_script(tmp_path: Path) -> None:
    mock_payload = [
        {
            "identifier": "sep:causation-metaphysics",
            "title": "The Metaphysics of Causation",
            "creators": ["Jonathan Schaffer"],
            "date": None,
            "description": "SEP entry",
            "url": "https://plato.stanford.edu/entries/causation-metaphysics/",
            "source": "sep_index",
            "edition_tier": "secondary_literature",
        }
    ]
    with patch(
        "scholar_engine.adapters.web_discovery.SepSearchClient.search",
        return_value=mock_payload,
    ):
        res_disc = runner.invoke(
            app,
            ["discover", "causation", "--source", "sep", "--base-dir", str(tmp_path), "--json"],
        )
    assert res_disc.exit_code == 0, res_disc.stdout
    disc_data = json.loads(res_disc.stdout)
    assert disc_data["total_results"] == 1
    assert disc_data["results"][0]["identifier"] == "sep:causation-metaphysics"

    demo_out = tmp_path / "demo.html"
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "build_demo.py"), "--out", str(demo_out)],
        check=True,
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )
    assert proc.returncode == 0
    demo_html = demo_out.read_text(encoding="utf-8")
    assert "ScholarEngine v2.3" in demo_html
    assert "aristotle:phys#194b23" in demo_html
    assert "russell:cause1913#p.1" in demo_html
    assert str(REPO_ROOT) not in demo_html
    assert "min-height: 0;" in demo_html
    assert "overscroll-behavior: contain;" in demo_html
    assert "flex-shrink: 0;" in demo_html
