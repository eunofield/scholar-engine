(() => {
  const I18N = {
    en: {
      nav_howto: "How to Use",
      nav_sources: "Primary Sources",
      nav_features: "Capabilities",
      nav_developers: "CLI Reference",
      hero_title: "An AI research workbench built for humanities and philosophy.",
      hero_subtitle:
        "Accumulate problem-driven research ledgers, align multilingual primary texts and layered notes by canonical pagination, verify every direct quote, and render offline reading pages.",
      cta_demo: "Open Research Ledger Demo ↗",
      preview_label: "Offline Academic Ledger · Click to browse full reading view",
      mock_q: "Research Question: What is Causality?",
      mock_r1: "Aligned by canonical pagination across editions and verified character-by-character against local primary texts.",
      mock_m1: "Parallel original and translation view with separated authorial, apparatus, and translator notes",
      mock_r2: "Kant, Critique of Pure Reason, Second Analogy A189/B232–A211/B256",
      mock_m2: "Unindexed references stay explicitly marked as pending leads until the local edition is ingested",
      preview_footer_l: "Problem Ledgers · Parallel Editions · Dual-Track Verification · Obsidian-Ready",
      preview_footer_r: "Open Full Demo ↗",
      howto_title: "No coding required: set up once, then collaborate in plain language",
      howto_lead:
        "If you use an AI assistant that reads and writes local files (Antigravity, Claude Code, Cursor, Codex, etc.), send the one-time setup instruction below, then guide your research through normal conversation.",
      prompt_label: "One-time setup: copy and send this instruction to your AI assistant",
      btn_copy: "Copy Instruction",
      btn_copy_short: "Copy",
      prompt_hint: "Tip: You do not need to memorize any CLI flags; this gives your AI assistant the exact workflow rules.",
      collab_title: "How to work with your AI assistant day to day",
      c1_num: "Workflow 1 · Start a Problem Ledger",
      c1_title: "Begin with a real question before gathering every book",
      c1_quote: '"Create a research ledger for \'What is causality?\', break down core sub-questions, compare major positions, and flag unindexed citations."',
      c1_note: "Your AI generates a structured Markdown ledger and renders an offline HTML reading page, keeping unindexed references clearly marked.",
      c2_num: "Workflow 2 · Parallel Reading & Cross-Search",
      c2_title: "Compare editions by canonical pagination across thinkers",
      c2_quote: '"Search across Aristotle, Hume, and Kant for necessity, and show Kant A189/B232 with German original, translation, and translator notes side by side."',
      c2_note: "Your AI retrieves exact passages and layered commentaries from local corpora instead of paraphrasing from memory.",
      c3_num: "Workflow 3 · Ingest on Demand",
      c3_title: "Add editions as your research deepens and resolve pending leads",
      c3_quote: '"Ingest the TEI-XML or PDF I just dropped in, and replace the matching pending leads in the causality ledger with verified anchors."',
      c3_note: "Bring in open corpora, Zotero items, or scanned PDFs anytime so your ledger grows alongside your reading.",
      c4_num: "Workflow 4 · Verify & Archive",
      c4_title: "Check every direct quote before drafting and keep assets in plain text",
      c4_quote: '"Verify all direct quotes and anchors in this draft, compile it into the local vault, and re-render the offline HTML reading page."',
      c4_note: "Deterministic checks guard against misquotes; read comfortably in any browser or open the Markdown vault in Obsidian anytime.",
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
      feat_title: "More than quote checking: a durable workflow for humanities inquiry",
      feat1_t: "Organize long-term inquiry around philosophical questions",
      feat1_d: "Read a single thinker in depth or run cross-scholar searches to track tensions across Aristotle, Hume, Kant, and contemporary literature in one evolving ledger.",
      feat2_t: "Parallel multilingual editions with layered commentary",
      feat2_d: "Retrieve original-language texts and translations under one canonical anchor while keeping authorial, apparatus, editorial, and translator notes cleanly separated.",
      feat3_t: "Hard separation between verified quotes and pending leads",
      feat3_d: "Every [@work_key#anchor] citation is checked deterministically against local primary texts; unindexed references remain explicitly flagged.",
      feat4_t: "Offline editorial HTML reader plus plain-text Obsidian vault",
      feat4_d: "Render clean single-file HTML pages with sticky navigation and verification counters while keeping all notes as plain Markdown with [[wikilinks]] on your own disk.",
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
