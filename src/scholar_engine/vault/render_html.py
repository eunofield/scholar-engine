"""Render ScholarEngine Markdown ledgers and drafts into self-contained academic HTML reading pages."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt


_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)
_HEADING_HTML_RE = re.compile(r"<h([1-3])>(.*?)</h\1>", re.S)
_PENDING_RE = re.compile(r"\[(?:待核验|TODO-VERIFY)\s*[:：]\s*([^\]]+)\]")
_CITE_RE = re.compile(r"\[@([^\]#]+)#([^\]]+)\]")
_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_INLINE_MATH_VAR_RE = re.compile(r"(?<!\\)\$([A-Za-z][A-Za-z0-9_']*)\$")
_RESIDUAL_BOLD_RE = re.compile(r"\*\*([^*\n<>]+?)\*\*")
_SAFE_INLINE_TAG_RE = re.compile(r"&lt;(/?(?:em|strong|code))&gt;")


def _split_frontmatter(md_text: str) -> tuple[dict[str, Any], str]:
    m = _FRONTMATTER_RE.match(md_text)
    if not m:
        return {}, md_text
    try:
        meta = yaml.safe_load(m.group(1)) or {}
        if not isinstance(meta, dict):
            meta = {}
    except Exception:
        meta = {}
    return meta, md_text[m.end() :]


def _escape_preserving_inline_tags(fragment: str) -> str:
    """Escape raw HTML while preserving safe inline formatting tags produced by Markdown."""
    escaped = html.escape(html.unescape(fragment.strip()), quote=True)
    return _SAFE_INLINE_TAG_RE.sub(r"<\1>", escaped)


def _decorate_scholar_badges(rendered_html: str) -> tuple[str, int, int]:
    """Highlight [待核验: ...], [@work_key#anchor], and [[wikilink]] as escaped academic pills."""
    pending_count = 0
    cite_count = 0

    def _safe(text: str) -> str:
        return html.escape(html.unescape(text.strip()), quote=True)

    def _repl_pending(m: re.Match[str]) -> str:
        nonlocal pending_count
        pending_count += 1
        note = _escape_preserving_inline_tags(m.group(1))
        return f'<span class="badge badge-pending" title="尚未入库本地底本，待补核">待核验：{note}</span>'

    def _repl_cite(m: re.Match[str]) -> str:
        nonlocal cite_count
        cite_count += 1
        wk = _safe(m.group(1))
        anc = _safe(m.group(2))
        return f'<span class="badge badge-cite" title="已锚定原典出处">{wk}#{anc}</span>'

    def _repl_wiki(m: re.Match[str]) -> str:
        label = _safe(m.group(1))
        return f'<span class="badge badge-wiki">{label}</span>'

    out = _PENDING_RE.sub(_repl_pending, rendered_html)
    out = _CITE_RE.sub(_repl_cite, out)
    out = _WIKILINK_RE.sub(_repl_wiki, out)
    return out, cite_count, pending_count


def _polish_academic_html(body_html: str) -> str:
    """Fix CJK-adjacent residual bold markers, format simple inline math vars, and wrap tables."""
    # Split out <code>...</code> and <pre>...</pre> blocks so we never mutate code literals
    parts = re.split(r"(<(?:pre|code)\b[^>]*>.*?</(?:pre|code)>)", body_html, flags=re.S)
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


_CJK_BOLD_RE = re.compile(r"\*\*([^*\n]+?[）”》】」])\*\*")


def _protect_cjk_bold(md_text: str) -> str:
    """Protect **...** spans ending in CJK closing punctuation from CommonMark mis-pairing."""
    parts = re.split(r"(```.*?```|`[^`\n]+`)", md_text, flags=re.S)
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
) -> dict[str, Any]:
    """Compile a Markdown ledger/draft into an offline, single-file editorial HTML page."""
    src = Path(md_path)
    if not src.exists():
        raise FileNotFoundError(f"Markdown file not found: {src}")

    raw = src.read_text(encoding="utf-8")
    meta, body_md = _split_frontmatter(raw)

    md_parser = MarkdownIt("commonmark").enable("table").enable("strikethrough")
    body_html = md_parser.render(_protect_cjk_bold(body_md))
    body_html = body_html.replace("@@SCHOLAR_STRONG_OPEN@@", "<strong>").replace("@@SCHOLAR_STRONG_CLOSE@@", "</strong>")
    body_html = _polish_academic_html(body_html)
    body_html, cite_count, pending_count = _decorate_scholar_badges(body_html)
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
    )

    meta_parts = [f"ScholarEngine 精读页", f"状态：{html.escape(status)}"]
    if scholars:
        meta_parts.append("关联学者：" + "、".join(html.escape(s) for s in scholars))
    meta_summary = " · ".join(meta_parts)

    page_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} · ScholarEngine 精读视图</title>
  <style>
    :root {{
      --bg: #F7F9F8;
      --surface: #FFFFFF;
      --surface-subtle: #EEF3F0;
      --ink: #13201B;
      --muted: #485B53;
      --border: rgba(19, 32, 27, 0.11);
      --accent: #1F5C48;
      --pending-bg: #FEF5E7;
      --pending-fg: #92400E;
      --pending-bd: #F3D19E;
      --cite-bg: #EAF4F0;
      --cite-fg: #1F5C48;
      --cite-bd: #B9DEC9;
      --wiki-bg: #EEF2FF;
      --wiki-fg: #3730A3;
      --wiki-bd: #C7D2FE;
      --text-heading: 1.25rem;
      --text-body: 1rem;
      --text-sm: 0.875rem;
    }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", "Segoe UI", sans-serif;
      line-height: 1.78;
      font-size: var(--text-body);
    }}
    .layout {{
      max-width: 1200px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: 232px minmax(0, 1fr);
      gap: 32px;
      padding: 36px 28px 72px;
    }}
    .sidebar {{
      position: sticky;
      top: 28px;
      align-self: start;
      padding: 4px 0;
    }}
    .sidebar-title {{
      font-size: var(--text-sm);
      font-weight: 700;
      color: var(--ink);
      margin: 0 0 12px;
      padding: 0 10px;
    }}
    .toc-link {{
      display: block;
      text-decoration: none;
      color: var(--muted);
      font-size: var(--text-sm);
      line-height: 1.5;
      padding: 6px 10px;
      border-radius: 8px;
      margin-bottom: 2px;
      transition: background 0.16s cubic-bezier(0.22, 1, 0.36, 1), color 0.16s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .toc-link:hover {{
      background: var(--surface-subtle);
      color: var(--accent);
    }}
    .toc-l3 {{ padding-left: 20px; }}
    .article {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 40px 48px;
      box-shadow: 0 4px 20px rgba(19, 32, 27, 0.03);
      min-width: 0;
    }}
    .meta-bar {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      justify-content: space-between;
      padding-bottom: 18px;
      margin-bottom: 24px;
      border-bottom: 1px solid var(--border);
      font-size: var(--text-sm);
      color: var(--muted);
    }}
    .meta-info {{
      line-height: 1.5;
    }}
    .meta-stat {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    h1 {{
      font-family: "Iowan Old Style", "Songti SC", "Noto Serif SC", Georgia, serif;
      font-size: clamp(1.65rem, 2.8vw, 2rem);
      line-height: 1.3;
      letter-spacing: -0.02em;
      margin: 0 0 22px;
      color: var(--ink);
    }}
    h2 {{
      font-family: "Iowan Old Style", "Songti SC", "Noto Serif SC", Georgia, serif;
      font-size: var(--text-heading);
      margin: 34px 0 14px;
      padding-bottom: 8px;
      border-bottom: 1px solid var(--border);
      color: var(--accent);
    }}
    h3 {{
      font-size: var(--text-body);
      font-weight: 700;
      margin: 24px 0 10px;
    }}
    p {{ margin: 0 0 14px; max-width: 68ch; }}
    blockquote {{
      margin: 16px 0;
      padding: 12px 16px;
      border-left: 3px solid var(--accent);
      background: var(--bg);
      color: var(--muted);
      border-radius: 0 8px 8px 0;
      font-size: var(--text-sm);
    }}
    blockquote p {{ margin: 0; max-width: none; }}
    .table-wrap {{
      width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      margin: 18px 0 24px;
      border: 1px solid var(--border);
      border-radius: 10px;
    }}
    table {{
      width: 100%;
      min-width: 680px;
      border-collapse: collapse;
      margin: 0;
      font-size: var(--text-sm);
      line-height: 1.65;
    }}
    th, td {{
      border-bottom: 1px solid var(--border);
      border-right: 1px solid var(--border);
      padding: 12px 14px;
      text-align: left;
      vertical-align: top;
    }}
    th:last-child, td:last-child {{ border-right: 0; }}
    tbody tr:last-child td {{ border-bottom: 0; }}
    th {{
      background: var(--surface-subtle);
      font-weight: 600;
      color: var(--ink);
      white-space: nowrap;
    }}
    tbody tr:nth-child(even) {{ background: #FAFCFB; }}
    ul, ol {{ padding-left: 22px; margin: 10px 0 16px; max-width: 68ch; }}
    li {{ margin-bottom: 8px; }}
    li.task-item {{ list-style: none; margin-left: -18px; }}
    .chk {{ color: var(--accent); margin-right: 6px; font-weight: 700; }}
    code {{
      background: var(--surface-subtle);
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 0.9em;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    var.math-var {{
      font-family: "Iowan Old Style", Georgia, "Times New Roman", serif;
      font-style: italic;
      font-weight: 500;
      padding: 0 1px;
    }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 6px;
      font-size: var(--text-sm);
      line-height: 1.5;
      border: 1px solid transparent;
      vertical-align: baseline;
    }}
    .badge-pending {{
      background: var(--pending-bg);
      color: var(--pending-fg);
      border-color: var(--pending-bd);
    }}
    .badge-cite {{
      background: var(--cite-bg);
      color: var(--cite-fg);
      border-color: var(--cite-bd);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    .badge-wiki {{
      background: var(--wiki-bg);
      color: var(--wiki-fg);
      border-color: var(--wiki-bd);
      font-weight: 500;
    }}
    .footer-note {{
      margin-top: 36px;
      padding-top: 16px;
      border-top: 1px solid var(--border);
      font-size: var(--text-sm);
      color: var(--muted);
    }}
    @media (max-width: 900px) {{
      .layout {{ grid-template-columns: 1fr; padding: 18px 14px 48px; gap: 20px; }}
      .sidebar {{ position: static; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 14px 12px; }}
      .article {{ padding: 24px 20px; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      html {{ scroll-behavior: auto; }}
      .toc-link {{ transition: none; }}
    }}
  </style>
</head>
<body>
  <div class="layout">
    <aside class="sidebar">
      <div class="sidebar-title">目录导航</div>
      {toc_html or '<div style="font-size:var(--text-sm);color:var(--muted);padding:0 10px;">（无二级标题）</div>'}
    </aside>
    <main class="article">
      <div class="meta-bar">
        <div class="meta-info">{meta_summary}</div>
        <div class="meta-stat">
          <span class="badge badge-cite">已核实锚点：{cite_count}</span>
          <span class="badge badge-pending">待核验线索：{pending_count}</span>
        </div>
      </div>
      {body_html}
      <div class="footer-note">
        源文件：<code>{html.escape(str(src))}</code> · 由 ScholarEngine v2.1 本地离线渲染（改稿请编辑原 Markdown 底稿）。
      </div>
    </main>
  </div>
</body>
</html>
"""

    out = Path(output_path) if output_path is not None else src.with_suffix(".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page_html, encoding="utf-8")

    return {
        "source_path": str(src),
        "output_path": str(out),
        "title": title,
        "verified_anchor_badges": cite_count,
        "pending_lead_badges": pending_count,
        "toc_count": len(toc_items),
    }
