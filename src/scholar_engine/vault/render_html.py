"""Render ScholarEngine Markdown ledgers and drafts into self-contained academic HTML reading pages."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt

from scholar_engine.db.normalize import normalize_anchor
from scholar_engine.db.store import CorpusStore
from scholar_engine.retrieval.cross_search import discover_ingested_scholars
from scholar_engine.retrieval.parallel import fetch_parallel
from scholar_engine.verify.citation_formatter import format_citations


_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)
_HEADING_HTML_RE = re.compile(r"<h([1-3])>(.*?)</h\1>", re.S)
_PENDING_RE = re.compile(r"\[(?:待核验|TODO-VERIFY)\s*[:：]\s*([^\]]+)\]")
_CITE_RE = re.compile(r"\[@([^\]#]+)#([^\]]+)\]")
_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_INLINE_MATH_VAR_RE = re.compile(r"(?<!\\)\$([A-Za-z][A-Za-z0-9_']*)\$")
_RESIDUAL_BOLD_RE = re.compile(r"\*\*([^*\n<>]+?)\*\*")
_SAFE_INLINE_TAG_RE = re.compile(r"&lt;(/?(?:em|strong|code))&gt;")
_CJK_BOLD_RE = re.compile(r"\*\*([^*\n]+?[）”》】」])\*\*")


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
        return str(src.resolve().relative_to(root))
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
        matched_norm, _ = normalize_anchor(matched_anc, fallback_section_granularity=True)
        passages_payload = []
        for p in ed.get("passages", []):
            p_anc = p.get("canonical_anchor") or ""
            p_norm, _ = normalize_anchor(p_anc, fallback_section_granularity=True)
            passages_payload.append(
                {
                    "canonical_anchor": p_anc,
                    "text_raw": p.get("text_raw") or "",
                    "is_match": bool(p_norm and matched_norm and p_norm == matched_norm),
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
    parts = re.split(r"(<(?:pre|code)\b[^>]*>.*?</(?:pre|code)>)", rendered_html, flags=re.S)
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


_DRAWER_SCRIPT = r"""
(function () {
  const dataEl = document.getElementById("scholar-sources-data");
  if (!dataEl) return;
  let sources = {};
  try {
    sources = JSON.parse(dataEl.textContent || "{}");
  } catch (_) {
    return;
  }

  const backdrop = document.getElementById("source-drawer-backdrop");
  const drawer = document.getElementById("source-drawer");
  const titleEl = document.getElementById("drawer-title");
  const subEl = document.getElementById("drawer-subtitle");
  const locatorEl = document.getElementById("drawer-locator");
  const citeTextEl = document.getElementById("drawer-cite-text");
  const copyBtn = document.getElementById("drawer-copy-cite");
  const bodyEl = document.getElementById("drawer-body");
  const closeBtn = document.getElementById("drawer-close");
  const citeTabs = document.querySelectorAll(".cite-tab");
  const layerTabs = document.querySelectorAll(".layer-tab");

  if (!drawer || !backdrop || !bodyEl) return;

  const LAYER_LABELS = {
    authorial: "作者原注",
    apparatus: "校勘异文",
    editorial: "编者注",
    translator: "译者注",
  };
  const TIER_LABELS = {
    critical_open: "权威批判版",
    private_authoritative: "本地权威版",
    public_domain_fallback: "公版底本",
    secondary_literature: "二阶文献",
  };

  const CITE_STORAGE_KEY = "scholar_engine_cite_style";
  const VALID_CITE_STYLES = ["short", "zh_humanities", "chicago", "gbt7714", "bibtex"];
  let savedCiteStyle = "short";
  try {
    const rawSaved = localStorage.getItem(CITE_STORAGE_KEY);
    if (rawSaved && VALID_CITE_STYLES.includes(rawSaved)) {
      savedCiteStyle = rawSaved;
    }
  } catch (_) {}

  let activeEntry = null;
  let activeCiteStyle = savedCiteStyle;
  let activeLayer = "all";
  let lastTrigger = null;

  function renderCiteBox() {
    if (!activeEntry || !citeTextEl) return;
    const cites = activeEntry.citations || {};
    citeTextEl.textContent = cites[activeCiteStyle] || cites.short || activeEntry.ref || "";
    citeTextEl.classList.toggle("is-code", activeCiteStyle === "bibtex");
    citeTabs.forEach((btn) => {
      const active = btn.getAttribute("data-cite-style") === activeCiteStyle;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  function renderDrawerBody() {
    if (!activeEntry) return;
    bodyEl.replaceChildren();

    const editions = Array.isArray(activeEntry.editions) ? activeEntry.editions : [];
    if (editions.length === 0) {
      const empty = document.createElement("p");
      empty.className = "drawer-empty";
      empty.textContent = "暂无可展示的平行底本段落。";
      bodyEl.appendChild(empty);
      return;
    }

    editions.forEach((ed) => {
      const card = document.createElement("section");
      card.className = "ed-card";

      const head = document.createElement("div");
      head.className = "ed-head";

      const nameWrap = document.createElement("div");
      nameWrap.className = "ed-title-wrap";
      const edTitle = document.createElement("strong");
      edTitle.textContent = ed.title_zh || ed.title_orig || ed.edition_id || "Primary Edition";
      nameWrap.appendChild(edTitle);
      if (ed.title_orig && ed.title_zh && ed.title_orig !== ed.title_zh) {
        const origSub = document.createElement("span");
        origSub.className = "ed-orig-sub";
        origSub.textContent = ed.title_orig;
        nameWrap.appendChild(origSub);
      }

      const badges = document.createElement("div");
      badges.className = "ed-badges";
      const metaPill = document.createElement("span");
      metaPill.className = "ed-pill";
      const tierLabel = TIER_LABELS[ed.edition_tier] || ed.edition_tier || "";
      metaPill.textContent = [ed.edition_id, ed.language, tierLabel].filter(Boolean).join(" · ");
      badges.appendChild(metaPill);

      head.appendChild(nameWrap);
      head.appendChild(badges);
      card.appendChild(head);

      const passages = Array.isArray(ed.passages) ? ed.passages : [];
      const pList = document.createElement("div");
      pList.className = "ed-passages";
      passages.forEach((p) => {
        const pWrap = document.createElement("div");
        pWrap.className = "ed-passage" + (p.is_match ? " is-match" : " is-ctx");
        if (p.canonical_anchor) {
          const ancSpan = document.createElement("span");
          ancSpan.className = "ed-anchor";
          ancSpan.textContent = p.canonical_anchor;
          pWrap.appendChild(ancSpan);
        }
        const txtSpan = document.createElement("span");
        txtSpan.className = "ed-text";
        txtSpan.textContent = p.text_raw || "";
        pWrap.appendChild(txtSpan);
        pList.appendChild(pWrap);
      });
      card.appendChild(pList);

      const notes = ed.notes || {};
      const layersToShow = activeLayer === "all"
        ? ["authorial", "apparatus", "editorial", "translator"]
        : [activeLayer];

      const collected = [];
      layersToShow.forEach((layer) => {
        const arr = Array.isArray(notes[layer]) ? notes[layer] : [];
        arr.forEach((nt) => collected.push({ layer, nt }));
      });

      const notesWrap = document.createElement("div");
      notesWrap.className = "ed-notes";
      if (collected.length === 0) {
        const noneEl = document.createElement("div");
        noneEl.className = "ed-notes-empty";
        noneEl.textContent = activeLayer === "all"
          ? "本版该锚点无分层附注。"
          : `本版该锚点无「${LAYER_LABELS[activeLayer] || activeLayer}」。`;
        notesWrap.appendChild(noneEl);
      } else {
        collected.forEach(({ layer, nt }) => {
          const row = document.createElement("div");
          row.className = `ed-note-row layer-${layer}`;

          const pill = document.createElement("span");
          pill.className = `layer-pill layer-${layer}`;
          pill.textContent = LAYER_LABELS[layer] || layer;
          row.appendChild(pill);

          const body = document.createElement("span");
          body.className = "ed-note-text";
          const marker = nt.note_marker ? `(${nt.note_marker}) ` : "";
          body.textContent = marker + (nt.text_raw || "");
          row.appendChild(body);
          notesWrap.appendChild(row);
        });
      }
      card.appendChild(notesWrap);
      bodyEl.appendChild(card);
    });
  }

  function openDrawer(ref, trigger) {
    const entry = sources[ref];
    if (!entry) return;
    activeEntry = entry;
    lastTrigger = trigger || null;

    const firstEd = (entry.editions && entry.editions[0]) || {};
    if (titleEl) {
      titleEl.textContent = firstEd.title_zh || firstEd.title_orig || entry.work_key || ref;
    }
    if (subEl) {
      subEl.textContent = `${entry.work_key}#${entry.anchor}`;
    }
    if (locatorEl) {
      const loc = firstEd.locator_uri;
      if (loc && (loc.startsWith("zotero://") || loc.startsWith("https://") || loc.startsWith("http://"))) {
        locatorEl.href = loc;
        locatorEl.hidden = false;
      } else {
        locatorEl.hidden = true;
      }
    }

    layerTabs.forEach((btn) => {
      const isActive = btn.getAttribute("data-layer") === activeLayer;
      btn.classList.toggle("is-active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    });

    renderCiteBox();
    renderDrawerBody();
    bodyEl.scrollTop = 0;

    backdrop.hidden = false;
    drawer.setAttribute("aria-hidden", "false");
    requestAnimationFrame(() => {
      backdrop.classList.add("is-open");
      drawer.classList.add("is-open");
    });
    if (closeBtn) closeBtn.focus();
  }

  function closeDrawer() {
    drawer.classList.remove("is-open");
    backdrop.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    setTimeout(() => {
      if (!drawer.classList.contains("is-open")) backdrop.hidden = true;
    }, 220);
    if (lastTrigger && typeof lastTrigger.focus === "function") {
      lastTrigger.focus();
    }
  }

  document.addEventListener("click", (ev) => {
    const btn = ev.target && ev.target.closest ? ev.target.closest("[data-cite-ref]") : null;
    if (btn) {
      openDrawer(btn.getAttribute("data-cite-ref"), btn);
    }
  });

  citeTabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeCiteStyle = btn.getAttribute("data-cite-style") || "short";
      try {
        localStorage.setItem(CITE_STORAGE_KEY, activeCiteStyle);
      } catch (_) {}
      renderCiteBox();
    });
  });

  layerTabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      activeLayer = btn.getAttribute("data-layer") || "all";
      layerTabs.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-pressed", String(active));
      });
      renderDrawerBody();
    });
  });

  if (copyBtn && citeTextEl) {
    copyBtn.addEventListener("click", () => {
      const txt = citeTextEl.textContent || "";
      const done = () => {
        const prev = copyBtn.textContent;
        copyBtn.textContent = "已复制 ✓";
        setTimeout(() => {
          copyBtn.textContent = prev;
        }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(done, () => fallbackCopy(txt, done));
      } else {
        fallbackCopy(txt, done);
      }
    });
  }

  function fallbackCopy(txt, done) {
    const ta = document.createElement("textarea");
    ta.value = txt;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      done();
    } catch (_) {}
    document.body.removeChild(ta);
  }

  if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
  backdrop.addEventListener("click", closeDrawer);

  // Floating Popover for [待核验] leads & Dual-Track Legend
  const popover = document.getElementById("scholar-popover");
  const popTitle = document.getElementById("popover-title");
  const popBody = document.getElementById("popover-body");
  const popClose = document.getElementById("popover-close");
  const guideBtn = document.getElementById("guide-toggle-btn");
  let popTrigger = null;

  function closePopover() {
    if (!popover || popover.hidden) return;
    popover.hidden = true;
    if (popTrigger && popTrigger.id === "guide-toggle-btn") {
      popTrigger.setAttribute("aria-expanded", "false");
    }
    popTrigger = null;
  }

  function positionPopover(trigger) {
    if (!popover || !trigger) return;
    popover.hidden = false;
    const rect = trigger.getBoundingClientRect();
    const popRect = popover.getBoundingClientRect();
    let top = rect.bottom + 8;
    if (top + popRect.height > window.innerHeight - 12) {
      const above = rect.top - popRect.height - 8;
      if (above >= 12) top = above;
    }
    top = Math.max(12, Math.min(top, window.innerHeight - popRect.height - 12));
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - popRect.width - 12));
    popover.style.top = `${Math.round(top)}px`;
    popover.style.left = `${Math.round(left)}px`;
  }

  function openPendingPopover(noteText, trigger) {
    if (!popover || !popTitle || !popBody) return;
    if (!popover.hidden && popTrigger === trigger) {
      closePopover();
      return;
    }
    popTrigger = trigger;
    popTitle.textContent = "为什么标为「待核验线索」？";
    popBody.replaceChildren();

    const clueBox = document.createElement("div");
    clueBox.className = "popover-clue";
    clueBox.textContent = noteText;
    popBody.appendChild(clueBox);

    const p1 = document.createElement("p");
    p1.className = "popover-text";
    p1.textContent =
      "「待核验」并不表示文献本身存疑，而是说明其全文底本尚未导入当前本地语料库，程序尚未完成逐字比对，因此绝不冒充已核实引文（在公开在线 Demo 中，仍在版权保护期内的现当代期刊与专著亦保持此状态）。";
    popBody.appendChild(p1);

    const p2 = document.createElement("p");
    p2.className = "popover-text popover-tip";
    p2.textContent =
      "本地研究时：将 PDF 放入 scholars/{id}/raw_drop/ 或连接 Zotero 7 本地 API / PhilArchive 入库，并运行 scholar topic-verify，即可转为绿色可点击锚点（支持右侧四层抽屉与 zotero:// 页码回跳）。";
    popBody.appendChild(p2);

    const actions = document.createElement("div");
    actions.className = "popover-actions";
    const copyClueBtn = document.createElement("button");
    copyClueBtn.type = "button";
    copyClueBtn.className = "drawer-copy-btn";
    copyClueBtn.textContent = "复制检索线索";
    copyClueBtn.addEventListener("click", () => {
      const done = () => {
        copyClueBtn.textContent = "已复制 ✓";
        setTimeout(() => {
          copyClueBtn.textContent = "复制检索线索";
        }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(noteText).then(done, () => fallbackCopy(noteText, done));
      } else {
        fallbackCopy(noteText, done);
      }
    });
    actions.appendChild(copyClueBtn);
    popBody.appendChild(actions);

    positionPopover(trigger);
  }

  function openGuidePopover(trigger) {
    if (!popover || !popTitle || !popBody) return;
    if (!popover.hidden && popTrigger === trigger) {
      closePopover();
      return;
    }
    popTrigger = trigger;
    if (guideBtn) guideBtn.setAttribute("aria-expanded", "true");
    popTitle.textContent = "双轨核验徽章说明";
    popBody.replaceChildren();

    const rows = [
      {
        pillClass: "badge badge-cite",
        pillText: "绿色胶囊 ↗",
        desc: "已入库本地底本并锚定标准页码/期卷（覆盖古籍原典与公版期刊论文）；点击滑出右侧四层原文对照抽屉并一键复制行内短注 / 中文人文脚注 / Chicago / GB/T 7714 / BibTeX。",
      },
      {
        pillClass: "badge badge-pending",
        pillText: "黄色徽章 ⓘ",
        desc: "尚未入库本地底本的工作线索（或在公开演示中受版权保护的现当代期刊与专著）；点击查看原因并一键复制题录线索以便本地补库。",
      },
    ];
    rows.forEach((item) => {
      const row = document.createElement("div");
      row.className = "popover-legend-row";
      const badge = document.createElement("span");
      badge.className = item.pillClass;
      badge.textContent = item.pillText;
      const desc = document.createElement("p");
      desc.className = "popover-text";
      desc.textContent = item.desc;
      row.appendChild(badge);
      row.appendChild(desc);
      popBody.appendChild(row);
    });

    positionPopover(trigger);
  }

  document.addEventListener("click", (ev) => {
    const target = ev.target;
    const citeTrigger = target && target.closest ? target.closest("[data-cite-ref]") : null;
    if (citeTrigger) {
      closePopover();
      return;
    }
    const pendingBtn = target && target.closest ? target.closest("[data-pending-note]") : null;
    if (pendingBtn) {
      openPendingPopover(pendingBtn.getAttribute("data-pending-note") || "", pendingBtn);
      return;
    }
    const gBtn = target && target.closest ? target.closest("#guide-toggle-btn") : null;
    if (gBtn) {
      openGuidePopover(gBtn);
      return;
    }
    if (popover && !popover.hidden && target && !popover.contains(target)) {
      closePopover();
    }
  });

  if (popClose) popClose.addEventListener("click", closePopover);
  window.addEventListener("scroll", closePopover, { passive: true });
  window.addEventListener("resize", closePopover, { passive: true });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (popover && !popover.hidden) {
        closePopover();
      }
      if (drawer.classList.contains("is-open")) {
        closeDrawer();
      }
    }
  });
})();
"""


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
    )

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
      --accent-soft: #E5F2EC;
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
      overflow-x: clip;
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
      max-width: 100%;
      overflow-wrap: anywhere;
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
    .drawer-hint {{
      display: block;
      margin-top: 4px;
      font-size: 0.8125rem;
      color: var(--accent);
    }}
    .meta-stat {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    h1 {{
      font-family: "Iowan Old Style", "Songti SC", "Noto Serif SC", Georgia, serif;
      font-size: clamp(1.55rem, 2.8vw, 2rem);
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
      min-width: 620px;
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
      max-width: 100%;
      overflow-wrap: anywhere;
    }}
    .badge-pending {{
      background: var(--pending-bg);
      color: var(--pending-fg);
      border-color: var(--pending-bd);
    }}
    button.badge-pending.is-pending-interactive {{
      cursor: pointer;
      font-family: inherit;
      text-align: left;
      transition: background 0.15s ease, border-color 0.15s ease;
    }}
    button.badge-pending.is-pending-interactive:hover {{
      background: #FDE9CB;
      border-color: #D97706;
    }}
    button.badge-guide {{
      cursor: pointer;
      font-family: inherit;
      background: var(--surface-subtle);
      color: var(--muted);
      border-color: var(--border);
      font-weight: 600;
      transition: color 0.15s ease, border-color 0.15s ease;
    }}
    button.badge-guide:hover {{
      color: var(--accent);
      border-color: var(--accent);
    }}
    .badge-cite {{
      background: var(--cite-bg);
      color: var(--cite-fg);
      border-color: var(--cite-bd);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    button.badge-cite.is-interactive {{
      cursor: pointer;
      font-weight: 600;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
    }}
    button.badge-cite.is-interactive:hover {{
      background: #D8EDE3;
      border-color: var(--accent);
      transform: translateY(-1px);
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

    /* Contextual Floating Popover */
    .scholar-popover {{
      position: fixed;
      z-index: 1050;
      width: min(390px, calc(100vw - 24px));
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      box-shadow: 0 14px 36px rgba(19, 32, 27, 0.16);
      padding: 14px 16px;
      font-size: 0.86rem;
      line-height: 1.55;
      color: var(--ink);
    }}
    .popover-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
    }}
    .popover-title {{
      font-size: 0.92rem;
      font-weight: 700;
      color: var(--ink);
    }}
    .popover-close {{
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--muted);
      border-radius: 6px;
      width: 26px;
      height: 26px;
      cursor: pointer;
      font-size: 0.85rem;
      line-height: 1;
      flex-shrink: 0;
    }}
    .popover-close:hover {{
      color: var(--ink);
      border-color: var(--accent);
    }}
    .popover-clue {{
      background: var(--pending-bg);
      border: 1px solid var(--pending-bd);
      color: var(--pending-fg);
      border-radius: 8px;
      padding: 7px 10px;
      font-size: 0.82rem;
      margin-bottom: 10px;
      overflow-wrap: anywhere;
    }}
    .popover-text {{
      margin: 0 0 8px;
      color: var(--ink);
      font-size: 0.83rem;
      max-width: none;
    }}
    .popover-tip {{
      color: var(--muted);
      background: var(--bg);
      border-radius: 8px;
      padding: 8px 10px;
      border: 1px solid var(--border);
    }}
    .popover-actions {{
      display: flex;
      justify-content: flex-end;
      margin-top: 8px;
    }}
    .popover-legend-row {{
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 5px;
      margin-bottom: 10px;
    }}
    .popover-legend-row:last-child {{
      margin-bottom: 0;
    }}

    /* Slide-over Primary Source Verification Drawer */
    .drawer-backdrop {{
      position: fixed;
      inset: 0;
      background: rgba(19, 32, 27, 0.35);
      opacity: 0;
      transition: opacity 0.2s ease;
      z-index: 1100;
    }}
    .drawer-backdrop.is-open {{
      opacity: 1;
    }}
    .source-drawer {{
      position: fixed;
      top: 0;
      right: 0;
      bottom: 0;
      height: 100vh;
      height: 100dvh;
      max-height: 100dvh;
      overflow: hidden;
      width: min(540px, 94vw);
      background: var(--surface);
      border-left: 1px solid var(--border);
      box-shadow: -12px 0 40px rgba(19, 32, 27, 0.15);
      z-index: 1200;
      display: flex;
      flex-direction: column;
      transform: translateX(100%);
      transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .source-drawer.is-open {{
      transform: translateX(0);
    }}
    .drawer-header {{
      flex-shrink: 0;
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      padding: 18px 20px 14px;
      border-bottom: 1px solid var(--border);
      background: var(--bg);
    }}
    .drawer-title {{
      margin: 0;
      font-size: 1.0625rem;
      line-height: 1.35;
      color: var(--ink);
    }}
    .drawer-sub-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-top: 6px;
    }}
    .drawer-anchor-pill {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.78rem;
      padding: 2px 7px;
      border-radius: 5px;
      background: var(--cite-bg);
      color: var(--cite-fg);
      border: 1px solid var(--cite-bd);
    }}
    .drawer-locator {{
      font-size: 0.8125rem;
      color: var(--accent);
      text-decoration: none;
      font-weight: 600;
    }}
    .drawer-locator:hover {{
      text-decoration: underline;
    }}
    .drawer-close {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      border-radius: 8px;
      width: 32px;
      height: 32px;
      cursor: pointer;
      font-size: 1rem;
      line-height: 1;
      flex-shrink: 0;
    }}
    .drawer-close:hover {{
      color: var(--ink);
      border-color: var(--accent);
    }}
    .drawer-cite-bar {{
      flex-shrink: 0;
      padding: 12px 20px;
      border-bottom: 1px solid var(--border);
      background: var(--surface);
    }}
    .drawer-tab-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
    }}
    .tab-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }}
    .cite-tab, .layer-tab {{
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--muted);
      font-size: 0.78rem;
      padding: 3px 9px;
      border-radius: 999px;
      cursor: pointer;
    }}
    .cite-tab.is-active, .layer-tab.is-active {{
      background: var(--accent);
      color: #FFFFFF;
      border-color: var(--accent);
    }}
    .drawer-copy-btn {{
      border: 1px solid var(--cite-bd);
      background: var(--cite-bg);
      color: var(--cite-fg);
      font-size: 0.78rem;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 6px;
      cursor: pointer;
    }}
    .drawer-cite-preview {{
      font-size: 0.84rem;
      color: var(--ink);
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
      line-height: 1.5;
      overflow-wrap: anywhere;
    }}
    .drawer-cite-preview.is-code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.78rem;
      white-space: pre-wrap;
    }}
    .drawer-layer-bar {{
      flex-shrink: 0;
      padding: 10px 20px;
      border-bottom: 1px solid var(--border);
      background: var(--surface-subtle);
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}
    .drawer-layer-label {{
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--muted);
      margin-right: 4px;
    }}
    .drawer-body {{
      flex: 1 1 auto;
      min-height: 0;
      overflow-y: auto;
      overscroll-behavior: contain;
      -webkit-overflow-scrolling: touch;
      padding: 16px 20px 28px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }}
    .ed-card {{
      flex-shrink: 0;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--surface);
      overflow: hidden;
    }}
    .ed-head {{
      padding: 10px 14px;
      background: var(--bg);
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}
    .ed-title-wrap {{
      display: flex;
      flex-direction: column;
      font-size: 0.9rem;
    }}
    .ed-orig-sub {{
      font-size: 0.78rem;
      color: var(--muted);
    }}
    .ed-pill {{
      font-size: 0.75rem;
      color: var(--muted);
      background: var(--surface);
      border: 1px solid var(--border);
      padding: 2px 8px;
      border-radius: 999px;
    }}
    .ed-passages {{
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}
    .ed-passage {{
      padding: 8px 10px;
      border-radius: 8px;
      font-size: 0.92rem;
      line-height: 1.65;
    }}
    .ed-passage.is-match {{
      background: var(--accent-soft);
      border-left: 3px solid var(--accent);
      color: var(--ink);
    }}
    .ed-passage.is-ctx {{
      color: var(--muted);
      background: #FAFCFB;
      font-size: 0.86rem;
    }}
    .ed-anchor {{
      display: inline-block;
      margin-right: 7px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--accent);
      background: var(--surface);
      border: 1px solid var(--cite-bd);
      padding: 0 5px;
      border-radius: 4px;
    }}
    .ed-notes {{
      border-top: 1px dashed var(--border);
      padding: 10px 14px 12px;
      background: #FCFDFC;
      display: flex;
      flex-direction: column;
      gap: 7px;
    }}
    .ed-notes-empty {{
      font-size: 0.8rem;
      color: var(--muted);
    }}
    .ed-note-row {{
      display: flex;
      align-items: baseline;
      gap: 8px;
      font-size: 0.83rem;
      line-height: 1.55;
    }}
    .layer-pill {{
      flex-shrink: 0;
      font-size: 0.72rem;
      font-weight: 600;
      padding: 1px 6px;
      border-radius: 4px;
      border: 1px solid transparent;
    }}
    .layer-pill.layer-authorial {{ background: #ECFDF5; color: #065F46; border-color: #A7F3D0; }}
    .layer-pill.layer-apparatus {{ background: #EEF2FF; color: #3730A3; border-color: #C7D2FE; }}
    .layer-pill.layer-editorial {{ background: #F3F4F6; color: #374151; border-color: #D1D5DB; }}
    .layer-pill.layer-translator {{ background: #FEF3C7; color: #92400E; border-color: #FCD34D; }}

    @media (max-width: 900px) {{
      .layout {{ grid-template-columns: 1fr; padding: 16px 12px 48px; gap: 18px; }}
      .sidebar {{ position: static; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 14px 12px; }}
      .article {{ padding: 22px 16px; }}
      table {{ min-width: 520px; }}
    }}
    @media (max-width: 640px) {{
      .source-drawer {{
        top: auto;
        bottom: 0;
        width: 100vw;
        height: 86dvh;
        border-left: 0;
        border-top: 1px solid var(--border);
        border-radius: 16px 16px 0 0;
        transform: translateY(100%);
      }}
      .source-drawer.is-open {{
        transform: translateY(0);
      }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      html {{ scroll-behavior: auto; }}
      .toc-link, .source-drawer, .drawer-backdrop {{ transition: none; }}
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
        <div class="meta-info">
          {meta_summary}
          {drawer_hint}
        </div>
        <div class="meta-stat">
          <span class="badge badge-cite">已核实锚点：{cite_count}</span>
          <span class="badge badge-pending">待核验线索：{pending_count}</span>
          <button type="button" id="guide-toggle-btn" class="badge badge-guide" aria-expanded="false" aria-controls="scholar-popover">? 徽章说明</button>
        </div>
      </div>
      {body_html}
      <div class="footer-note">
        源文件：<code>{html.escape(display_src)}</code> · 由 ScholarEngine v2.2 本地离线渲染（改稿请编辑原 Markdown 底稿）。
      </div>
    </main>
  </div>

  <div id="scholar-popover" class="scholar-popover" role="dialog" aria-labelledby="popover-title" hidden>
    <div class="popover-head">
      <span id="popover-title" class="popover-title"></span>
      <button id="popover-close" type="button" class="popover-close" aria-label="关闭说明浮窗">✕</button>
    </div>
    <div id="popover-body"></div>
  </div>

  <div id="source-drawer-backdrop" class="drawer-backdrop" hidden></div>
  <aside id="source-drawer" class="source-drawer" aria-hidden="true" aria-labelledby="drawer-title">
    <div class="drawer-header">
      <div>
        <h2 id="drawer-title" class="drawer-title">原典对照</h2>
        <div class="drawer-sub-row">
          <span id="drawer-subtitle" class="drawer-anchor-pill"></span>
          <a id="drawer-locator" class="drawer-locator" href="#" target="_blank" rel="noopener noreferrer" hidden>跳转定位 ↗</a>
        </div>
      </div>
      <button id="drawer-close" type="button" class="drawer-close" aria-label="关闭原典对照抽屉">✕</button>
    </div>

    <div class="drawer-cite-bar">
      <div class="drawer-tab-row">
        <div class="tab-group" role="group" aria-label="引文格式">
          <button type="button" class="cite-tab is-active" data-cite-style="short" aria-pressed="true">行内短注</button>
          <button type="button" class="cite-tab" data-cite-style="zh_humanities" aria-pressed="false">中文人文脚注</button>
          <button type="button" class="cite-tab" data-cite-style="chicago" aria-pressed="false">Chicago</button>
          <button type="button" class="cite-tab" data-cite-style="gbt7714" aria-pressed="false">GB/T 7714</button>
          <button type="button" class="cite-tab" data-cite-style="bibtex" aria-pressed="false">BibTeX</button>
        </div>
        <button id="drawer-copy-cite" type="button" class="drawer-copy-btn">复制引文</button>
      </div>
      <div id="drawer-cite-text" class="drawer-cite-preview"></div>
    </div>

    <div class="drawer-layer-bar" role="group" aria-label="四层注释筛选">
      <span class="drawer-layer-label">四层注疏：</span>
      <button type="button" class="layer-tab is-active" data-layer="all" aria-pressed="true">全部</button>
      <button type="button" class="layer-tab" data-layer="authorial" aria-pressed="false">作者原注</button>
      <button type="button" class="layer-tab" data-layer="apparatus" aria-pressed="false">校勘异文</button>
      <button type="button" class="layer-tab" data-layer="editorial" aria-pressed="false">编者注</button>
      <button type="button" class="layer-tab" data-layer="translator" aria-pressed="false">译者注</button>
    </div>

    <div id="drawer-body" class="drawer-body"></div>
  </aside>

  <script id="scholar-sources-data" type="application/json">{safe_sources_json}</script>
  <script>{_DRAWER_SCRIPT}</script>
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
        "embedded_source_count": len(sources_map),
        "toc_count": len(toc_items),
    }
