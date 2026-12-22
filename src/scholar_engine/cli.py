"""Typer CLI entrypoint for ScholarEngine (`scholar ...`)."""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from scholar_engine.adapters.web_discovery import discover_secondary_literature
from scholar_engine.config import load_manifest, resolve_scholar_dir
from scholar_engine.db.store import CorpusStore
from scholar_engine.pipeline.doctor import run_doctor
from scholar_engine.pipeline.ingest import ingest_scholar
from scholar_engine.pipeline.onboard import init_scholar
from scholar_engine.pipeline.presets import install_preset, list_presets
from scholar_engine.pipeline.qa_gate import run_qa
from scholar_engine.retrieval.cross_search import search_across_scholars
from scholar_engine.retrieval.parallel import fetch_parallel
from scholar_engine.retrieval.search import expand_query_with_glossary, search_corpus
from scholar_engine.vault.compiler import CompileVerificationError, compile_to_vault
from scholar_engine.vault.render_html import render_markdown_to_html
from scholar_engine.vault.topic import init_topic_workspace, verify_topic_draft
from scholar_engine.verify.quote_verifier import verify_draft


# Ensure UTF-8 console output on Windows terminals (Ancient Greek, CJK, symbols)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        with contextlib.suppress(OSError, ValueError):
            _stream.reconfigure(encoding="utf-8", errors="replace")


app = typer.Typer(
    name="scholar",
    help="ScholarEngine v2.3 (by Eunofield · https://scholar.eunofield.com): Primary-source corpus engine and deterministic quote verifier. Source-available, free for personal & noncommercial use.",
    no_args_is_help=True,
)
preset_app = typer.Typer(
    help="List and install built-in public-domain starter scholar presets.",
    no_args_is_help=True,
)
app.add_typer(preset_app, name="preset")
console = Console()


def _emit(payload: Any, *, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))


def _open_store(scholar_id: str, base_dir: Path | None) -> CorpusStore:
    db_path = resolve_scholar_dir(scholar_id, base_dir) / "corpus.db"
    if not db_path.exists():
        typer.echo(f"Error: corpus database not found at {db_path}. Run `scholar ingest {scholar_id}` first.", err=True)
        raise typer.Exit(code=1)
    return CorpusStore(db_path)


@app.command("doctor")
def cmd_doctor(
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Inspect core runtime and optional companion tools (Obsidian, Zotero, MinerU, vec)."""
    report = run_doctor(base_dir=base_dir)
    if as_json:
        _emit(report, as_json=True)
        return
    core_table = Table(title="ScholarEngine Core Runtime")
    core_table.add_column("Component")
    core_table.add_column("Status")
    core_table.add_column("Version / Path")
    for item in report["core"]:
        status = "[green]READY[/green]" if item["ready"] else "[red]MISSING[/red]"
        core_table.add_row(item["name"], status, str(item["version_or_path"]))
    console.print(core_table)

    comp_table = Table(title="Optional Companion Tools")
    comp_table.add_column("Tool")
    comp_table.add_column("Status")
    comp_table.add_column("Guidance")
    for comp in report["companions"]:
        if comp["ready"]:
            status = "[green]READY[/green]"
        elif comp["installed"]:
            status = "[yellow]NEEDS SETUP[/yellow]"
        else:
            status = "[dim]NOT INSTALLED[/dim]"
        comp_table.add_row(comp["name"], status, escape(comp["setup_hint_zh"]))
    console.print(comp_table)


@preset_app.command("list")
def cmd_preset_list(
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """List built-in public-domain starter scholar presets."""
    presets = list_presets()
    if as_json:
        _emit({"presets": presets}, as_json=True)
        return
    table = Table(title="Built-in Public-Domain Starter Presets")
    table.add_column("ID")
    table.add_column("Scholars")
    table.add_column("Description")
    for p in presets:
        table.add_row(p["id"], ", ".join(p["scholars"]), escape(p["description_zh"]))
    console.print(table)


@preset_app.command("install")
def cmd_preset_install(
    preset_id: str = typer.Argument(..., help="Preset identifier (see `scholar preset list`)"),
    force: bool = typer.Option(False, "--force", help="Overwrite existing preset files and manifest.yaml"),
    ingest: bool = typer.Option(True, "--ingest/--no-ingest", help="Automatically ingest installed scholars"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Install and ingest a built-in public-domain starter preset."""
    try:
        result = install_preset(preset_id, base_dir=base_dir, force=force, ingest=ingest)
    except (ValueError, FileNotFoundError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    if as_json:
        _emit(result, as_json=True)
        return
    console.print(
        f"[bold green]Installed preset[/bold green] {escape(preset_id)}: "
        f"{', '.join(result['scholars_installed'])}"
    )
    for res in result["ingest_results"]:
        total_p = sum(i["passage_count"] for i in res["ingested"])
        total_n = sum(i["note_count"] for i in res["ingested"])
        console.print(f"  - {res['scholar_id']}: {total_p} passages, {total_n} notes")


@app.command("discover")
def cmd_discover(
    query: str = typer.Argument(..., help="Search keyword for secondary literature discovery"),
    source: str = typer.Option("all", "--source", help="Source: all | sep | philarchive"),
    from_date: str | None = typer.Option(None, "--from-date", help="Optional PhilArchive OAI from date (YYYY-MM-DD)"),
    set_spec: str | None = typer.Option(None, "--set-spec", help="Optional PhilArchive OAI set spec"),
    limit: int = typer.Option(10, "--limit", help="Maximum results per source"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Discover secondary literature via SEP index and/or PhilArchive OAI-PMH."""
    try:
        result = discover_secondary_literature(
            query,
            source=source,
            from_date=from_date,
            set_spec=set_spec,
            limit=limit,
            base_dir=base_dir,
        )
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if as_json:
        _emit(result, as_json=True)
        return
    table = Table(title=f"Secondary Literature Discovery: {query}")
    table.add_column("Source")
    table.add_column("Title")
    table.add_column("Creators")
    table.add_column("Date")
    table.add_column("URL")
    for item in result["results"]:
        table.add_row(
            escape(str(item.get("source") or "")),
            escape(str(item.get("title") or "")),
            escape(", ".join(item.get("creators") or [])),
            escape(str(item.get("date") or "-")),
            escape(str(item.get("url") or "-")),
        )
    console.print(table)
    if result["errors"]:
        console.print("[yellow]Source errors:[/yellow]")
        for err in result["errors"]:
            console.print(f"  - {escape(err['source'])}: {escape(err['error'])}")
    console.print(
        "[dim]Note: All discovery hits are secondary_literature. "
        "Tag as [待核验: ...] in drafts until primary texts are ingested locally.[/dim]"
    )


@app.command("init")
def cmd_init(
    scholar_id: str = typer.Argument(..., help="Unique scholar identifier, e.g. plato or aristotle"),
    force: bool = typer.Option(False, "--force", help="Overwrite existing manifest.yaml"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Initialize a scholar workspace and probe open registries + local Zotero."""
    result = init_scholar(scholar_id, base_dir=base_dir, force=force)
    if as_json:
        _emit(result, as_json=True)
        return
    console.print(f"[bold green]Initialized[/bold green] scholar workspace: {result['scholar_dir']}")
    console.print(f"Manifest: {result['manifest_path']} (created={result['created_manifest']})")
    if result["matched_open_registries"]:
        console.print("Matched Tier 1 open corpora:")
        for reg in result["matched_open_registries"]:
            console.print(f"  - {reg['id']}: {reg['name']} ({reg['format']})")
    else:
        console.print("No Tier 1 open corpus matched automatically; configure sources in manifest.yaml.")
    console.print(f"Local Zotero 7 API available: {result['zotero_local_api_available']}")


@app.command("ingest")
def cmd_ingest(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    work_key: str | None = typer.Option(None, "--work-key", help="Optional single work_key to ingest"),
    with_vec: bool = typer.Option(False, "--with-vec", help="Build optional local vector index"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Run corpus ingestion pipeline into SQLite IR and deterministic ToC JSON."""
    result = ingest_scholar(scholar_id, base_dir=base_dir, work_key=work_key, with_vec=with_vec)
    if as_json:
        _emit(result, as_json=True)
        return
    table = Table(title=f"Ingest Summary: {scholar_id}")
    table.add_column("Work ID")
    table.add_column("Passages", justify="right")
    table.add_column("Notes", justify="right")
    table.add_column("ToC", justify="right")
    table.add_column("Anchor Coverage", justify="right")
    for item in result["ingested"]:
        table.add_row(
            item["work_id"],
            str(item["passage_count"]),
            str(item["note_count"]),
            str(item["toc_count"]),
            f"{item['anchor_coverage']:.1%}",
        )
    console.print(table)
    if result["skipped"]:
        console.print("[yellow]Skipped sources:[/yellow]")
        for s in result["skipped"]:
            console.print(f"  - {s['work_id']} ({s['adapter']}): {s['reason']}")


@app.command("qa")
def cmd_qa(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Run automated QA gate and write scholars/{scholar_id}/qa_report.md."""
    try:
        report = run_qa(scholar_id, base_dir=base_dir)
    except FileNotFoundError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    if as_json:
        _emit(report, as_json=True)
        return
    console.print(f"QA Status for [bold]{scholar_id}[/bold]: [bold]{report['status'].upper()}[/bold]")
    console.print(f"Report written to: {report['report_path']}")
    for w in report["works"]:
        console.print(
            f"  - {w['work_id']} {escape('[' + w['edition_tier'] + ']')}: "
            f"{w['passage_count']} passages, {w['note_count']} notes, "
            f"anchor coverage {w['anchor_coverage']:.1%} ({w['status']})"
        )
    if report["warnings"]:
        console.print("[yellow]Warnings:[/yellow]")
        for warn in report["warnings"]:
            console.print(f"  - {warn}")


@app.command("toc")
def cmd_toc(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    work_key: str | None = typer.Option(None, "--work-key", help="Filter by work_key"),
    depth: int = typer.Option(2, "--depth", help="Maximum heading depth"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Display deterministic table of contents with start/end anchors."""
    with _open_store(scholar_id, base_dir) as store:
        nodes = store.get_toc(work_key=work_key, max_depth=depth)
    if as_json:
        _emit({"scholar_id": scholar_id, "nodes": nodes}, as_json=True)
        return
    if not nodes:
        console.print("No ToC nodes found.")
        return
    for n in nodes:
        indent = "  " * max(0, n["level"] - 1)
        span = ""
        if n["start_anchor"]:
            span = f" [{n['start_anchor']}–{n['end_anchor'] or n['start_anchor']}]"
        console.print(f"{indent}- ({n['work_key']}:{n['edition_id']}) {n['title']}{span}")


@app.command("search")
def cmd_search(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    query: str = typer.Argument(..., help="Search query (supports original language & Chinese)"),
    mode: str = typer.Option("fts", "--mode", help="Search mode: fts | hybrid"),
    work_key: str | None = typer.Option(None, "--work-key", help="Filter by work_key"),
    language: str | None = typer.Option(None, "--lang", help="Filter by ISO language code"),
    category: str | None = typer.Option(
        None,
        "--category",
        help="Comma-separated work categories: core_treatise,minor_work,lectures,correspondence,nachlass,secondary",
    ),
    core_first: bool = typer.Option(
        True,
        "--core-first/--no-core-first",
        help="Boost canonical core treatises over lectures/nachlass/secondary works",
    ),
    expand_terms: bool = typer.Option(
        False,
        "--expand-terms",
        help="Auto-expand query using manifest term_glossary",
    ),
    limit: int = typer.Option(10, "--limit", help="Maximum number of results"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Search scholar corpus via FTS5 (or hybrid RRF)."""
    categories = [c.strip() for c in category.split(",") if c.strip()] if category else None
    glossary = None
    expanded_terms: list[str] = []
    if expand_terms:
        with contextlib.suppress(FileNotFoundError):
            glossary = load_manifest(scholar_id, base_dir).term_glossary
            expanded_terms = expand_query_with_glossary(query, glossary)

    with _open_store(scholar_id, base_dir) as store:
        hits = search_corpus(
            store,
            query,
            mode=mode,
            work_key=work_key,
            language=language,
            categories=categories,
            core_first=core_first,
            limit=limit,
            glossary=glossary,
            expand_terms=expand_terms,
        )
    if as_json:
        payload: dict[str, Any] = {"scholar_id": scholar_id, "query": query, "mode": mode, "hits": hits}
        if expand_terms:
            payload["expanded_terms"] = expanded_terms
        _emit(payload, as_json=True)
        return
    if not hits:
        console.print(f"No matches for '{query}'.")
        return
    for i, h in enumerate(hits, start=1):
        anchor = h["canonical_anchor"] or "-"
        tag = escape(f"[{h['work_key']}#{anchor}]")
        console.print(
            f"[bold]{i}. {tag}[/bold] ({h['edition_id']}, {h['language']}): "
            f"{escape(h['text_raw'][:160])}"
        )


@app.command("fetch")
def cmd_fetch(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    work_key: str = typer.Option(..., "--work-key", help="Logical work key, e.g. plato:euthyphro"),
    anchor: str = typer.Option(..., "--anchor", help="Canonical anchor, e.g. 2a or 5d"),
    edition_id: str | None = typer.Option(None, "--edition", help="Specific edition_id"),
    all_editions: bool = typer.Option(False, "--all-editions", help="Fetch all parallel editions"),
    window: int = typer.Option(0, "--window", help="Number of surrounding passages (±window)"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Fetch exact primary-source passages, parallel editions, and layered notes."""
    with _open_store(scholar_id, base_dir) as store:
        result = fetch_parallel(
            store,
            scholar_id,
            work_key,
            anchor,
            edition_id=edition_id,
            all_editions=all_editions,
            window=window,
        )
    if as_json:
        _emit(result, as_json=True)
        return
    if not result["editions"]:
        console.print(f"[red]No passages found for {work_key}#{anchor}.[/red]")
        raise typer.Exit(code=1)
    for ed in result["editions"]:
        console.print(
            f"\n[bold cyan]== {ed['work_key']} | {ed['edition_id']} ({ed['language']}, {ed['edition_tier']}) ==[/bold cyan]"
        )
        if ed.get("citations"):
            console.print(f"Cite: {escape(ed['citations']['short'])}")
        if ed["locator_uri"]:
            console.print(f"Locator: {ed['locator_uri']}")
        for p in ed["passages"]:
            console.print(f"  [{p['canonical_anchor'] or '-'}] {p['text_raw']}")
        for layer, nlist in ed["notes"].items():
            if nlist:
                console.print(f"  [dim]Notes ({layer}):[/dim]")
                for nt in nlist:
                    console.print(f"    ({nt['note_marker']}) {nt['text_raw']}")


@app.command("verify")
def cmd_verify(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    draft_path: Path = typer.Argument(..., help="Path to Markdown draft with [@work_key#anchor]"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Deterministically verify all anchors and direct quotations in a Markdown draft."""
    with _open_store(scholar_id, base_dir) as store:
        report = verify_draft(store, scholar_id, draft_path)
    if as_json:
        _emit(report, as_json=True)
    else:
        status_label = "[bold green]PASS[/bold green]" if report["ok"] else "[bold red]FAIL[/bold red]"
        anc_only = report.get("anchor_only", 0)
        anc_suffix = f", {anc_only} ANCHOR_ONLY" if anc_only > 0 else ""
        console.print(
            f"Verification {status_label}: {report['passed']} PASS, "
            f"{report['warned']} WARN, {report['failed']} FAIL{anc_suffix} "
            f"(total {report['total_claims']})"
        )
        color_map = {"PASS": "green", "ANCHOR_ONLY": "cyan", "WARN": "yellow", "FAIL": "red"}
        for item in report["items"]:
            color = color_map[item["status"]]
            score_str = f" score={item['score']}" if item["score"] is not None else ""
            cite_ref = escape(f"[@{item['work_key']}#{item['anchor']}]")
            console.print(
                f"  Line {item['line_num']}: [{color}]{item['status']}[/{color}] "
                f"{cite_ref}{score_str} — {escape(item['reason'])}"
            )
            if item["diff"]:
                console.print(f"[dim]{item['diff']}[/dim]")
    if not report["ok"]:
        raise typer.Exit(code=1)


@app.command("compile")
def cmd_compile(
    scholar_id: str = typer.Argument(..., help="Scholar identifier"),
    topic: str = typer.Option(..., "--topic", help="Topic slug for vault note filename"),
    from_draft: Path = typer.Option(..., "--from", help="Verified Markdown draft path"),
    category: str = typer.Option("concepts", "--category", help="Vault subfolder: concepts | scholars | drafts"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Verify a draft and compile it into an Obsidian-compatible vault note with wikilinks."""
    try:
        result = compile_to_vault(
            scholar_id=scholar_id,
            topic_slug=topic,
            draft_path=from_draft,
            base_dir=base_dir,
            category=category,
        )
    except CompileVerificationError as exc:
        if as_json:
            _emit({"ok": False, "error": str(exc), "verification": exc.report}, as_json=True)
        else:
            console.print(f"[bold red]Compile blocked:[/bold red] {escape(str(exc))}")
        raise typer.Exit(code=1) from exc

    if as_json:
        _emit(result, as_json=True)
        return
    console.print(f"[bold green]Compiled[/bold green] verified note to: {result['output_path']}")
    console.print(f"Verified claims: {result['verified_claims']} | Wikilinks: {', '.join(result['wikilinks'])}")


@app.command("topic-init")
def cmd_topic_init(
    topic_slug: str = typer.Argument(..., help="Topic slug, e.g. causality-and-determination"),
    question: str = typer.Option(..., "--question", "-q", help="Core research question"),
    scholars: str | None = typer.Option(None, "--scholars", help="Comma-separated scholar IDs"),
    force: bool = typer.Option(False, "--force", help="Overwrite existing ledger.md"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Initialize a problem-driven research workspace and Question Ledger under vault/topics/."""
    scholar_list = [s.strip() for s in scholars.split(",") if s.strip()] if scholars else None
    result = init_topic_workspace(
        topic_slug,
        question,
        base_dir=base_dir,
        scholars=scholar_list,
        force=force,
    )
    if as_json:
        _emit(result, as_json=True)
        return
    console.print(f"[bold green]Initialized topic[/bold green]: {result['ledger_path']}")
    console.print(f"Core question: {escape(result['question'])}")


@app.command("cross-search")
def cmd_cross_search(
    query: str = typer.Argument(..., help="Search query across multiple scholar corpora"),
    scholars: str | None = typer.Option(None, "--scholars", help="Comma-separated scholar IDs (default: all)"),
    mode: str = typer.Option("fts", "--mode", help="Search mode: fts | hybrid"),
    work_key: str | None = typer.Option(None, "--work-key", help="Optional work_key scope filter"),
    language: str | None = typer.Option(None, "--lang", help="Optional ISO language filter"),
    category: str | None = typer.Option(
        None,
        "--category",
        help="Comma-separated work categories: core_treatise,minor_work,lectures,correspondence,nachlass,secondary",
    ),
    core_first: bool = typer.Option(
        True,
        "--core-first/--no-core-first",
        help="Boost canonical core treatises over lectures/nachlass/secondary works",
    ),
    expand_terms: bool = typer.Option(
        False,
        "--expand-terms",
        help="Auto-expand query using each scholar manifest's term_glossary",
    ),
    limit: int = typer.Option(15, "--limit", help="Maximum total hits"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Federated search across all (or selected) scholar databases via cross-scholar RRF."""
    scholar_list = [s.strip() for s in scholars.split(",") if s.strip()] if scholars else None
    categories = [c.strip() for c in category.split(",") if c.strip()] if category else None
    result = search_across_scholars(
        query,
        base_dir=base_dir,
        scholars=scholar_list,
        mode=mode,
        work_key=work_key,
        language=language,
        categories=categories,
        core_first=core_first,
        expand_terms=expand_terms,
        total_limit=limit,
    )
    if as_json:
        _emit(result, as_json=True)
        return
    if not result["hits"]:
        console.print(f"No cross-scholar matches for '{escape(query)}'.")
        return
    for i, h in enumerate(result["hits"], start=1):
        anchor = h["canonical_anchor"] or "-"
        tag = escape(f"[{h['scholar_id']} | {h['work_key']}#{anchor}]")
        console.print(
            f"[bold]{i}. {tag}[/bold] ({h['edition_id']}, {h['language']}): "
            f"{escape(h['text_raw'][:150])}"
        )


@app.command("topic-verify")
def cmd_topic_verify(
    draft_path: Path = typer.Argument(..., help="Path to problem-driven Markdown draft"),
    scholars: str | None = typer.Option(None, "--scholars", help="Comma-separated scholar IDs (default: all)"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    r"""Dual-track verifier: verifies cross-scholar \[@work_key#anchor] quotes and lists \[待核验: ...] leads."""
    scholar_list = [s.strip() for s in scholars.split(",") if s.strip()] if scholars else None
    report = verify_topic_draft(draft_path, base_dir=base_dir, scholars=scholar_list)
    if as_json:
        _emit(report, as_json=True)
    else:
        status_label = "[bold green]PASS[/bold green]" if report["ok"] else "[bold red]FAIL[/bold red]"
        anc_only = report.get("anchor_only", 0)
        anc_suffix = f", {anc_only} ANCHOR_ONLY" if anc_only > 0 else ""
        console.print(
            f"Topic Verification {status_label}: {report['passed']} PASS, "
            f"{report['warned']} WARN, {report['failed']} FAIL{anc_suffix} "
            f"| Pending leads: {report['pending_verification_count']}"
        )
        color_map = {"PASS": "green", "ANCHOR_ONLY": "cyan", "WARN": "yellow", "FAIL": "red"}
        for item in report["items"]:
            color = color_map[item["status"]]
            cite_ref = escape(f"[@{item['work_key']}#{item['anchor']}]")
            score_str = f" score={item['score']}" if item["score"] is not None else ""
            console.print(
                f"  Line {item['line_num']}: [{color}]{item['status']}[/{color}] "
                f"{cite_ref}{score_str} — {escape(item['reason'])}"
            )
        if report["pending_leads"]:
            console.print("[yellow]Unverified working leads ([待核验]):[/yellow]")
            for lead in report["pending_leads"]:
                console.print(f"  Line {lead['line_num']}: {escape(lead['note'])}")
    if not report["ok"]:
        raise typer.Exit(code=1)


@app.command("render")
def cmd_render(
    md_path: Path = typer.Argument(..., help="Path to Markdown ledger or draft"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Optional output .html path"),
    base_dir: Path | None = typer.Option(None, "--base-dir", help="Repository root directory"),
    embed_sources: bool = typer.Option(
        True,
        "--embed-sources/--no-embed-sources",
        help="Embed parallel primary texts and 4-layer notes for interactive verification drawer",
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit compact machine-readable JSON"),
) -> None:
    """Render a Markdown ledger or draft into an offline, editorial HTML reading page."""
    try:
        result = render_markdown_to_html(
            md_path,
            output_path=out,
            base_dir=base_dir,
            embed_sources=embed_sources,
        )
    except FileNotFoundError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    if as_json:
        _emit(result, as_json=True)
        return
    console.print(f"[bold green]Rendered HTML[/bold green]: {result['output_path']}")
    console.print(
        f"Verified anchors: {result['verified_anchor_badges']} "
        f"(embedded drawer: {result['embedded_source_count']}) | "
        f"Pending leads: {result['pending_lead_badges']}"
    )


if __name__ == "__main__":
    app()
