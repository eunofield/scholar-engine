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


  // Gentle, non-blocking support reminder after sustained usage (>= 14 days and >= 5 opens)
  (function initSupportBar() {
    try {
      if (window.self !== window.top) return;
    } catch (_) {
      return;
    }
    const STORAGE_KEY = "eunofield_scholar_engine_usage_v1";
    const MIN_DAYS = 14;
    const MIN_OPENS = 5;
    const SNOOZE_DAYS = 30;
    const DAY_MS = 24 * 60 * 60 * 1000;

    let state = null;
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) state = JSON.parse(raw);
    } catch (_) {
      return;
    }
    const now = Date.now();
    if (!state || typeof state !== "object") {
      state = { firstSeen: now, opens: 0, dismissed: false, snoozeUntil: 0 };
    }
    state.opens = (Number(state.opens) || 0) + 1;
    if (!state.firstSeen) state.firstSeen = now;
    const save = () => {
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
      } catch (_) {}
    };
    save();

    if (state.dismissed) return;
    if (state.snoozeUntil && now < state.snoozeUntil) return;
    if (state.opens < MIN_OPENS) return;
    if (now - state.firstSeen < MIN_DAYS * DAY_MS) return;

    if (document.getElementById("euno-support-bar")) return;
    const bar = document.createElement("aside");
    bar.id = "euno-support-bar";
    bar.className = "euno-support-bar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "支持项目");

    const text = document.createElement("div");
    text.className = "euno-support-text";
    text.textContent =
      "学术引擎（ScholarEngine）已陪伴你完成多次原典阅读与核验。如果觉得有帮助，欢迎自愿支持它的持续维护，也可以到 Eunofield 晴旷之野了解背后的愿景。";

    const actions = document.createElement("div");
    actions.className = "euno-support-actions";

    const supportLink = document.createElement("a");
    supportLink.className = "euno-support-btn is-primary";
    supportLink.href = "https://eunofield.com/support";
    supportLink.target = "_blank";
    supportLink.rel = "noopener noreferrer";
    supportLink.textContent = "支持与了解 Eunofield 晴旷之野 ↗";

    const laterBtn = document.createElement("button");
    laterBtn.type = "button";
    laterBtn.className = "euno-support-dismiss";
    laterBtn.textContent = "以后再说";
    laterBtn.addEventListener("click", () => {
      state.snoozeUntil = Date.now() + SNOOZE_DAYS * DAY_MS;
      save();
      bar.hidden = true;
    });

    const neverBtn = document.createElement("button");
    neverBtn.type = "button";
    neverBtn.className = "euno-support-dismiss";
    neverBtn.textContent = "不再提示";
    neverBtn.addEventListener("click", () => {
      state.dismissed = true;
      save();
      bar.hidden = true;
    });

    actions.appendChild(supportLink);
    actions.appendChild(laterBtn);
    actions.appendChild(neverBtn);
    bar.appendChild(text);
    bar.appendChild(actions);
    document.body.appendChild(bar);
  })();
})();
