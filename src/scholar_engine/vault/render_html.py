"""Render ScholarEngine Markdown ledgers and drafts into self-contained academic HTML reading pages."""

from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt

from scholar_engine.db.normalize import normalize_anchor
from scholar_engine.db.store import CorpusStore
from scholar_engine.retrieval.cross_search import discover_ingested_scholars
from scholar_engine.retrieval.parallel import fetch_parallel
from scholar_engine.verify.citation_formatter import format_citations


TEMPLATES_DIR = Path(__file__).with_name("templates")

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.DOTALL)
_HEADING_HTML_RE = re.compile(r"<h([1-3])>(.*?)</h\1>", re.DOTALL)
_CODE_BLOCK_HTML_RE = re.compile(r"(<(?:pre|code)\b[^>]*>.*?</(?:pre|code)>)", re.DOTALL)
_MD_CODE_RE = re.compile(r"(```.*?```|`[^`\n]+`)", re.DOTALL)
_PENDING_RE = re.compile(r"\[(?:待核验|TODO-VERIFY)\s*[:：]\s*([^\]]+)\]")
_CITE_RE = re.compile(r"\[@([^\]#]+)#([^\]]+)\]")
_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_INLINE_MATH_VAR_RE = re.compile(r"(?<!\\)\$([A-Za-z][A-Za-z0-9_']*)\$")
_RESIDUAL_BOLD_RE = re.compile(r"\*\*([^*\n<>]+?)\*\*")
_SAFE_INLINE_TAG_RE = re.compile(r"&lt;(/?(?:em|strong|code))&gt;")
_CJK_BOLD_RE = re.compile(r"\*\*([^*\n]+?[）”》】」])\*\*")


@lru_cache(maxsize=4)
def _load_template_asset(name: str) -> str:
    return (TEMPLATES_DIR / name).read_text(encoding="utf-8")


def _split_frontmatter(md_text: str) -> tuple[dict[str, Any], str]:
    m = _FRONTMATTER_RE.match(md_text)
    if not m:
        return {}, md_text
    try:
        meta = yaml.safe_load(m.group(1)) or {}
        if not isinstance(meta, dict):
            meta = {}
    except yaml.YAMLError:
        meta = {}
    return meta, md_text[m.end() :]


def _escape_preserving_inline_tags(fragment: str) -> str:
    """Escape raw HTML while preserving safe inline formatting tags produced by Markdown."""
    escaped = html.escape(html.unescape(fragment.strip()), quote=True)
    return _SAFE_INLINE_TAG_RE.sub(r"<\1>", escaped)


def _resolve_project_root(src: Path, base_dir: Path | None) -> Path:
    if base_dir is not None:
        return Path(base_dir).resolve()
    src_resolved = src.resolve()
    for candidate in (src_resolved.parent, *src_resolved.parents):
        if (candidate / "scholars").is_dir():
            return candidate
    cwd_resolved = Path.cwd().resolve()
    if (cwd_resolved / "scholars").is_dir():
        return cwd_resolved
    return src_resolved.parent


def _display_source_label(src: Path, root: Path) -> str:
    try:
        return src.resolve().relative_to(root).as_posix()
    except ValueError:
        return src.name


def _extract_unique_cite_refs(body_md: str) -> list[tuple[str, str]]:
    seen: set[tuple[str, str]] = set()
    refs: list[tuple[str, str]] = []
    for m in _CITE_RE.finditer(body_md):
        wk = m.group(1).strip()
        anc = m.group(2).strip()
        key = (wk, anc)
        if key not in seen:
            seen.add(key)
            refs.append(key)
    return refs


def _build_source_entry(
    scholar_id: str,
    work_key: str,
    anchor: str,
    parallel_res: dict[str, Any],
) -> dict[str, Any]:
    editions_payload: list[dict[str, Any]] = []
    for ed in parallel_res.get("editions", []):
        matched_anc = ed.get("matched_anchor") or anchor
        _, matched_keys = normalize_anchor(matched_anc, fallback_section_granularity=True)
        matched_set = set(matched_keys)
        passages_payload = []
        for p in ed.get("passages", []):
            p_anc = p.get("canonical_anchor") or ""
            _, p_keys = normalize_anchor(p_anc, fallback_section_granularity=True)
            passages_payload.append(
                {
                    "canonical_anchor": p_anc,
                    "text_raw": p.get("text_raw") or "",
                    "is_match": bool(matched_set and p_keys and (matched_set & set(p_keys))),
                }
            )
        notes_payload = {
            layer: [
                {
                    "note_marker": nt.get("note_marker") or "",
                    "canonical_anchor": nt.get("canonical_anchor") or "",
                    "text_raw": nt.get("text_raw") or "",
                }
                for nt in ed.get("notes", {}).get(layer, [])
            ]
            for layer in ("authorial", "apparatus", "editorial", "translator")
        }
        editions_payload.append(
            {
                "edition_id": ed.get("edition_id") or "",
                "edition_tier": ed.get("edition_tier") or "",
                "language": ed.get("language") or "",
                "citation_scheme": ed.get("citation_scheme") or "",
                "title_orig": ed.get("title_orig") or "",
                "title_zh": ed.get("title_zh") or "",
                "matched_anchor": matched_anc,
                "locator_uri": ed.get("locator_uri"),
                "citations": ed.get("citations")
                or format_citations(
                    scholar_id,
                    work_key,
                    matched_anc,
                    title_orig=ed.get("title_orig"),
                    title_zh=ed.get("title_zh"),
                    edition_id=ed.get("edition_id"),
                    citation_scheme=ed.get("citation_scheme"),
                    language=ed.get("language"),
                    biblio=ed.get("biblio"),
                ),
                "passages": passages_payload,
                "notes": notes_payload,
            }
        )
    top_cites = parallel_res.get("citations") or (
        editions_payload[0]["citations"]
        if editions_payload
        else format_citations(scholar_id, work_key, anchor)
    )
    return {
        "ref": f"{work_key}#{anchor}",
        "scholar_id": scholar_id,
        "work_key": work_key,
        "anchor": anchor,
        "citations": top_cites,
        "editions": editions_payload,
    }


def _collect_embedded_sources(
    body_md: str,
    root: Path,
    extra_sources: dict[str, Any] | None = None,
) -> dict[str, Any]:
    refs = _extract_unique_cite_refs(body_md)
    if not refs and not extra_sources:
        return {}

    sources_map: dict[str, Any] = {}
    stores: dict[str, CorpusStore] = {}
    known_scholars = discover_ingested_scholars(root)

    def _get_store(sid: str) -> CorpusStore | None:
        if sid in stores:
            return stores[sid]
        db_path = root / "scholars" / sid / "corpus.db"
        if not db_path.exists():
            return None
        stores[sid] = CorpusStore(db_path)
        return stores[sid]

    try:
        for wk, anc in refs:
            ref_key = f"{wk}#{anc}"
            if extra_sources and ref_key in extra_sources:
                entry = dict(extra_sources[ref_key])
                entry.setdefault("ref", ref_key)
                entry.setdefault("work_key", wk)
                entry.setdefault("anchor", anc)
                if "citations" not in entry:
                    sid_guess = str(entry.get("scholar_id") or (wk.split(":", 1)[0] if ":" in wk else "unknown"))
                    ed0 = (entry.get("editions") or [{}])[0]
                    entry["citations"] = format_citations(
                        sid_guess,
                        wk,
                        str(entry.get("anchor") or anc),
                        title_orig=ed0.get("title_orig"),
                        title_zh=ed0.get("title_zh"),
                        edition_id=ed0.get("edition_id"),
                        citation_scheme=ed0.get("citation_scheme"),
                        language=ed0.get("language"),
                        biblio=ed0.get("biblio"),
                    )
                sources_map[ref_key] = entry
                continue

            candidate_sids: list[str] = []
            if ":" in wk:
                prefix = wk.split(":", 1)[0].strip().lower()
                if prefix in known_scholars:
                    candidate_sids.append(prefix)
            for sid in known_scholars:
                if sid not in candidate_sids:
                    candidate_sids.append(sid)

            for sid in candidate_sids:
                store = _get_store(sid)
                if store is None:
                    continue
                res = fetch_parallel(store, sid, wk, anc, all_editions=True, window=1)
                if res.get("edition_count", 0) > 0:
                    sources_map[ref_key] = _build_source_entry(sid, wk, anc, res)
                    break
    finally:
        for store in stores.values():
            store.close()

    return sources_map


def _decorate_scholar_badges(
    rendered_html: str,
    sources_map: dict[str, Any] | None = None,
) -> tuple[str, int, int]:
    """Highlight [待核验: ...], [@work_key#anchor], and [[wikilink]] as escaped academic pills."""
    pending_count = 0
    cite_count = 0
    sources_map = sources_map or {}

    def _safe(text: str) -> str:
        return html.escape(html.unescape(text.strip()), quote=True)

    def _repl_pending(m: re.Match[str]) -> str:
        nonlocal pending_count
        pending_count += 1
        raw_note = html.unescape(m.group(1).strip())
        note_html = _escape_preserving_inline_tags(m.group(1))
        note_attr = html.escape(raw_note, quote=True)
        return (
            f'<button type="button" class="badge badge-pending is-pending-interactive" '
            f'data-pending-note="{note_attr}" '
            f'title="尚未入库本地底本 · 点击查看核验说明">'
            f'待核验：{note_html} ⓘ</button>'
        )

    def _repl_cite(m: re.Match[str]) -> str:
        nonlocal cite_count
        cite_count += 1
        wk_raw = html.unescape(m.group(1)).strip()
        anc_raw = html.unescape(m.group(2)).strip()
        ref_key = f"{wk_raw}#{anc_raw}"
        if ref_key in sources_map:
            short_cite = ((sources_map[ref_key].get("citations") or {}).get("short") or "").strip()
            label = short_cite or ref_key
            return (
                f'<button type="button" class="badge badge-cite is-interactive" '
                f'data-cite-ref="{html.escape(ref_key, quote=True)}" '
                f'title="已核实原典锚点 {html.escape(ref_key, quote=True)} · 点击查看四层原文对照">'
                f'{html.escape(label, quote=True)} ↗</button>'
            )
        return f'<span class="badge badge-cite" title="已锚定原典出处">{_safe(wk_raw)}#{_safe(anc_raw)}</span>'

    def _repl_wiki(m: re.Match[str]) -> str:
        label = _safe(m.group(1))
        return f'<span class="badge badge-wiki">{label}</span>'

    out_parts: list[str] = []
    parts = _CODE_BLOCK_HTML_RE.split(rendered_html)
    for idx, chunk in enumerate(parts):
        if idx % 2 == 1:
            out_parts.append(chunk)
            continue
        chunk = _PENDING_RE.sub(_repl_pending, chunk)
        chunk = _CITE_RE.sub(_repl_cite, chunk)
        chunk = _WIKILINK_RE.sub(_repl_wiki, chunk)
        out_parts.append(chunk)
    return "".join(out_parts), cite_count, pending_count


def _polish_academic_html(body_html: str) -> str:
    """Fix CJK-adjacent residual bold markers, format simple inline math vars, and wrap tables."""
    parts = _CODE_BLOCK_HTML_RE.split(body_html)
    polished: list[str] = []
    for idx, chunk in enumerate(parts):
        if idx % 2 == 1:
            polished.append(chunk)
            continue
        chunk = _RESIDUAL_BOLD_RE.sub(r"<strong>\1</strong>", chunk)
        chunk = _INLINE_MATH_VAR_RE.sub(r'<var class="math-var">\1</var>', chunk)
        polished.append(chunk)
    out = "".join(polished)
    out = out.replace("<table>", '<div class="table-wrap"><table>')
    out = out.replace("</table>", "</table></div>")
    return out


def _inject_heading_ids_and_toc(body_html: str) -> tuple[str, list[tuple[int, str, str]]]:
    toc: list[tuple[int, str, str]] = []
    counter = 0

    def _repl(m: re.Match[str]) -> str:
        nonlocal counter
        level = int(m.group(1))
        inner = m.group(2)
        plain = re.sub(r"<[^>]+>", "", inner).strip()
        counter += 1
        hid = f"sec-{counter}"
        toc.append((level, hid, plain))
        return f'<h{level} id="{hid}">{inner}</h{level}>'

    updated = _HEADING_HTML_RE.sub(_repl, body_html)
    return updated, toc


def _protect_cjk_bold(md_text: str) -> str:
    """Protect **...** spans ending in CJK closing punctuation from CommonMark mis-pairing."""
    parts = _MD_CODE_RE.split(md_text)
    out: list[str] = []
    for idx, chunk in enumerate(parts):
        if idx % 2 == 1:
            out.append(chunk)
            continue
        out.append(_CJK_BOLD_RE.sub(r"@@SCHOLAR_STRONG_OPEN@@\1@@SCHOLAR_STRONG_CLOSE@@", chunk))
    return "".join(out)


def render_markdown_to_html(
    md_path: Path,
    *,
    output_path: Path | None = None,
    base_dir: Path | None = None,
    embed_sources: bool = True,
    extra_sources: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile a Markdown ledger/draft into an offline, single-file editorial HTML page."""
    src = Path(md_path)
    if not src.exists():
        raise FileNotFoundError(f"Markdown file not found: {src}")

    root = _resolve_project_root(src, base_dir)
    raw = src.read_text(encoding="utf-8")
    meta, body_md = _split_frontmatter(raw)

    sources_map = _collect_embedded_sources(body_md, root, extra_sources=extra_sources) if embed_sources else {}

    md_parser = MarkdownIt("commonmark").enable("table").enable("strikethrough")
    body_html = md_parser.render(_protect_cjk_bold(body_md))
    body_html = body_html.replace("@@SCHOLAR_STRONG_OPEN@@", "<strong>").replace("@@SCHOLAR_STRONG_CLOSE@@", "</strong>")
    body_html = _polish_academic_html(body_html)
    body_html, cite_count, pending_count = _decorate_scholar_badges(body_html, sources_map=sources_map)
    body_html, toc_items = _inject_heading_ids_and_toc(body_html)

    # Render task list checkboxes cleanly (tight and loose lists)
    body_html = body_html.replace("<li>[ ] ", '<li class="task-item"><span class="chk">☐</span> ')
    body_html = body_html.replace("<li><p>[ ] ", '<li class="task-item"><p><span class="chk">☐</span> ')
    body_html = body_html.replace("<li>[x] ", '<li class="task-item done"><span class="chk">☑</span> ')
    body_html = body_html.replace("<li><p>[x] ", '<li class="task-item done"><p><span class="chk">☑</span> ')

    title = str(meta.get("question") or meta.get("topic") or src.stem)
    scholars = [str(s) for s in (meta.get("scholars") or [])]
    status = str(meta.get("status") or ("verified" if meta.get("verified") else "active"))

    toc_html = "\n".join(
        f'<a class="toc-link toc-l{lvl}" href="#{hid}">{html.escape(label)}</a>'
        for lvl, hid, label in toc_items
        if lvl in (2, 3)
    ) or '<div style="font-size:var(--text-sm);color:var(--muted);padding:0 10px;">（无二级标题）</div>'

    meta_parts = ["ScholarEngine 精读页", f"状态：{html.escape(status)}"]
    if scholars:
        meta_parts.append("关联学者：" + "、".join(html.escape(s) for s in scholars))
    meta_summary = " · ".join(meta_parts)

    display_src = _display_source_label(src, root)
    safe_sources_json = json.dumps(sources_map, ensure_ascii=False).replace("</", "<\\/")
    drawer_hint = (
        '<span class="drawer-hint">点击绿色引文胶囊可展开四层原文对照抽屉</span>'
        if sources_map
        else ""
    )

    template = _load_template_asset("report.html")
    styles = _load_template_asset("report.css")
    drawer_script = _load_template_asset("drawer.js")

    replacements = {
        "__TITLE__": html.escape(title),
        "__STYLES__": styles,
        "__TOC_HTML__": toc_html,
        "__META_SUMMARY__": meta_summary,
        "__DRAWER_HINT__": drawer_hint,
        "__CITE_COUNT__": str(cite_count),
        "__PENDING_COUNT__": str(pending_count),
        "__BODY_HTML__": body_html,
        "__DISPLAY_SRC__": html.escape(display_src),
        "__SOURCES_JSON__": safe_sources_json,
        "__DRAWER_SCRIPT__": drawer_script,
    }
    page_html = template
    for token, value in replacements.items():
        page_html = page_html.replace(token, value)

    out = Path(output_path) if output_path is not None else src.with_suffix(".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page_html, encoding="utf-8")

    return {
        "source_path": str(src),
        "output_path": str(out),
        "title": title,
        "verified_anchor_badges": cite_count,
        "pending_lead_badges": pending_count,
        "embedded_source_count": len(sources_map),
        "toc_count": len(toc_items),
    }
