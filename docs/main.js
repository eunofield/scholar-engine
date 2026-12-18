(() => {
  const I18N = {
    en: {
      nav_howto: "How to Use",
      nav_sources: "Primary Sources",
      nav_features: "Verification & Reading",
      nav_developers: "CLI Reference",
      hero_title: "Make every primary-source citation in AI humanities research verifiable.",
      hero_subtitle:
        "A local-first primary corpus and deterministic quote verifier that aligns multilingual editions by canonical pagination and renders offline reading pages.",
      cta_demo: "Open Ledger Demo ↗",
      preview_label: "Offline Academic Ledger · Click to browse full page",
      mock_q: "Research Question: What is Causality?",
      mock_r1: "Verified character-by-character against local primary texts via canonical anchors.",
      mock_m1: "Parallel original and translation view with separated authorial and translator notes",
      mock_r2: "Kant, Critique of Pure Reason, Second Analogy A189/B232–A211/B256",
      mock_m2: "Unindexed references stay explicitly marked as pending leads and never pose as verified quotes",
      preview_footer_l: "Dual-track verifier · Offline HTML · Obsidian-ready",
      preview_footer_r: "Open Full Demo ↗",
      howto_title: "No coding required: send this message to your AI assistant",
      howto_lead:
        "If you use an AI assistant that reads and writes local files (Antigravity, Claude Code, Cursor, Codex, etc.), paste the instruction below to set up the workspace and enforce citation checks.",
      prompt_label: "Copy and send this instruction to your AI assistant",
      btn_copy: "Copy Instruction",
      btn_copy_short: "Copy",
      prompt_hint: "Tip: You do not need to memorize any CLI flags; this gives your AI assistant the exact workflow rules.",
      step1_num: "Step 1",
      step1_title: "Start with a question ledger",
      step1_desc: "Break a philosophical question into sub-questions and positions while unindexed citations stay marked as pending leads.",
      step2_num: "Step 2",
      step2_title: "Ingest primary texts on demand",
      step2_desc: "Add TEI-XML, Kanripo KRP, Zotero items, or MinerU PDFs; search across scholars and verify quotes deterministically.",
      step3_num: "Step 3",
      step3_title: "Read offline HTML, archive in Obsidian",
      step3_desc: "Open clean single-file HTML pages in your browser while keeping plain Markdown and [[wikilinks]] in your local vault.",
      sources_title: "Open humanities corpora and local PDFs in one canonical store",
      sources_lead: "Preserve canonical marginal pagination and separate authorial, apparatus, editorial, and translator notes cleanly.",
      src1_t: "Classical & European TEI-XML",
      src1_d: "Native parsing for Perseus, First1KGreek, and DTA TEI-XML with Stephanus, Bekker, and Kant A/B anchors.",
      src2_t: "Classical Chinese (Kanripo KRP)",
      src2_d: "Parses Kanripo KRP structure while preserving juan/chapter hierarchy and inline commentary notes.",
      src3_t: "MinerU PDF Post-Processing",
      src3_d: "Strips running headers/footers, rejoins hyphenated line wraps, and routes footnotes into dedicated note layers.",
      src4_t: "Zotero 7 Local API",
      src4_d: "Syncs local Zotero bibliographic items and generates exact zotero://open-pdf page jump links.",
      src5_t: "Personal Markdown Translations",
      src5_d: "Ingest your own Markdown translations or notes and align them alongside original-language editions.",
      src6_t: "PhilArchive Discovery",
      src6_d: "Built-in OAI-PMH discovery adapter to gather open-access contemporary philosophy leads.",
      feat_title: "Strict scholarly verification built into everyday reading",
      feat1_t: "Hard separation between verified quotes and pending leads",
      feat1_d: "Every [@work_key#anchor] citation is checked deterministically against local primary texts; unindexed references remain explicitly flagged.",
      feat2_t: "Research by philosophical problem across multiple thinkers",
      feat2_d: "Run federated cross-search across Aristotle, Hume, Kant, and more, collecting findings into a single problem ledger.",
      feat3_t: "Double-click to read in any browser, zero cloud lock-in",
      feat3_d: "Render any Markdown ledger into a self-contained editorial HTML page with sticky ToC and verification counters.",
      feat4_t: "Plain-text knowledge assets stay on your own disk",
      feat4_d: "Every note uses clean YAML frontmatter and [[wikilinks]] under vault/, ready for Obsidian whenever you want a graph view.",
      dev_title: "Manual CLI Usage (Optional)",
      dev_lead: "If you use the AI assistant prompt above, you can skip this section. Provided for developers who prefer running commands directly.",
      dev_toggle: "Show CLI examples (developers only)",
      cmd1_t: "Init & Ingest",
      cmd2_t: "Topic Ledger & Cross-Search",
      cmd3_t: "HTML Render & Verify",
      footer_copy: "© 2026 Eunofield · ScholarEngine (MIT License)",
      footer_demo: "Ledger Demo",
      footer_skill: "AI Protocol (SKILL.md)",
    },
  };

  const zhDefaults = {};
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    zhDefaults[el.getAttribute("data-i18n")] = el.textContent;
  });

  const promptZh = document.getElementById("agent-prompt-text")?.textContent || "";
  const promptEn =
    "Please read AGENTS.md and skills/scholar-research/SKILL.md in https://github.com/eunofield/scholar-engine, clone and initialize ScholarEngine locally. When assisting with my philosophy or humanities research: start a problem ledger under vault/topics/, mark any unindexed citation as [待核验: ...], verify all indexed [@work_key#anchor] quotes with scholar fetch and scholar topic-verify before citing, and run scholar render after each update to produce an offline HTML reading page.";

  function applyLang(lang) {
    document.documentElement.lang = lang === "en" ? "en" : "zh-Hans";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (lang === "en" && I18N.en[key]) {
        el.textContent = I18N.en[key];
      } else if (zhDefaults[key]) {
        el.textContent = zhDefaults[key];
      }
    });
    const promptEl = document.getElementById("agent-prompt-text");
    if (promptEl) {
      promptEl.textContent = lang === "en" ? promptEn : promptZh;
    }
    document.querySelectorAll(".lang-option").forEach((btn) => {
      const active = btn.getAttribute("data-lang") === lang;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  document.querySelectorAll(".lang-option").forEach((btn) => {
    btn.addEventListener("click", () => applyLang(btn.getAttribute("data-lang")));
  });

  const header = document.getElementById("site-header");
  if (header) {
    const onScroll = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = document.getElementById(btn.getAttribute("data-copy-target"));
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.textContent.trim());
        const prev = btn.textContent;
        btn.textContent = document.documentElement.lang === "en" ? "Copied ✓" : "已复制 ✓";
        setTimeout(() => {
          btn.textContent = prev;
        }, 1600);
      } catch {
        // Fallback ignored in restricted contexts
      }
    });
  });
})();
