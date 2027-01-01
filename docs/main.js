(() => {
  const I18N = {
    en: {
      skip_link: "Skip to main content",
      meta_desc: "ScholarEngine (by Eunofield): a local-first AI research workbench for humanities and philosophy. Organize question-based notes, compare originals and translations by canonical pagination, verify every direct quote word for word, and render clean offline reading pages.",
      aria_home: "ScholarEngine home",
      aria_nav: "Primary navigation",
      aria_demo: "Open full sample research note",
      nav_howto: "How to Use",
      nav_sources: "Books & Sources",
      nav_features: "Capabilities",
      nav_developers: "Developers",
      nav_share: "Share",
      nav_support: "Support",
      nav_menu: "Menu",
      hero_title: "An AI research workbench built for humanities and philosophy.",
      hero_subtitle:
        "No technical background required. Ask your AI assistant to organize question-based notes, compare original texts with translations by standard pagination, check every direct quote, and build clean offline reading pages.",
      cta_quickstart: "Quick Start ↓",
      cta_demo: "View a Sample Research Note ↗",
      preview_label: "Offline Research Note Sample · Click to read the full page",
      mock_q: "Research Question: What is Causality?",
      status_verified: "✓ Verified",
      mock_r1: "Kant, KrV B232: click any verified citation pill to slide out the 4-layer primary-source drawer.",
      mock_m1: "Original text and translation side by side, with apparatus, editorial & translator notes separated and one-click citation copy",
      status_pending: "Pending",
      mock_r2: 'David Lewis (1973), "Causation" (Copyrighted Journal Article)',
      mock_m2: "Stays flagged until added locally; click to open an explanation popover and copy the bibliographic clue",
      preview_footer_l: "Verified vs. pending clearly separated · Works offline · Stays on your computer",
      preview_footer_r: "Open Full Sample ↗",
      howto_title: "No coding required: set up once, then work together in plain conversation",
      howto_lead:
        "Works with any AI assistant that can read and write files on your computer (including WorkBuddy, Antigravity, Claude Code, Cursor, Trae, Codex, and other desktop assistants). Send the setup message once, then guide your research naturally.",
      prompt_label: "One-time setup: copy and send this message to your AI assistant",
      btn_copy: "Copy Message",
      btn_copy_short: "Copy",
      prompt_hint: "Tip: You do not need to understand the technical words inside the box; they are simply operating instructions for your AI assistant.",
      collab_title: "How to collaborate with your AI assistant day to day",
      c1_num: "Scenario 1 · Start from a Question",
      c1_title: "Begin researching before gathering every book",
      c1_quote: '"Create a research note on \'What is causality?\', break down the core sub-questions, compare major thinkers, and flag every unverified citation."',
      c1_note: "Your AI builds a structured note and an offline reading page, clearly flagging every reference that has not yet been checked against a local edition.",
      c2_num: "Scenario 2 · Parallel Reading & Cross-Search",
      c2_title: "Read original texts beside translations across thinkers",
      c2_quote: '"Search across Aristotle, Hume, and Kant for passages on necessity, and show Kant A189/B232 with the German original, translation, and translator notes side by side."',
      c2_note: "Your AI pulls the exact passages and layered notes straight from your local books instead of paraphrasing from memory.",
      c3_num: "Scenario 3 · Add Books as You Go",
      c3_title: "Drop in new editions anytime and turn leads into verified citations",
      c3_quote: '"Add the book I just placed in the folder to my library, and replace the matching pending leads in my causality note with verified citations."',
      c3_note: "No need to assemble a huge library on day one; your notes grow more grounded with every primary text you add.",
      c4_num: "Scenario 4 · Final Check & Archiving",
      c4_title: "Verify every direct quote before drafting and keep plain-text files",
      c4_quote: '"Check all direct quotes and page references in this draft, save it to my local research library, and refresh the offline reading page."',
      c4_note: "Direct quotes are verified word for word before saving. Read comfortably in any browser or open your plain-text notes in Obsidian anytime.",
      sources_title: "Bring the books and papers you actually use into one organized library",
      sources_lead: "Every book keeps its standard scholarly pagination while separating main text, author notes, critical apparatus, and translator notes cleanly.",
      src1_t: "Open Classical & European Editions",
      src1_d: "Supports open academic editions in Ancient Greek, Latin, and German, preserving Stephanus, Bekker, and Kant A/B pagination.",
      src2_t: "Classical Chinese Texts & Commentaries",
      src2_d: "Preserves volume, chapter, and traditional inline commentary structure, with unified search across simplified and traditional characters.",
      src3_t: "Scanned Academic PDF Books",
      src3_d: "Cleans running headers and broken hyphenated lines, and moves bottom footnotes into a separate commentary layer so reading stays uninterrupted.",
      src4_t: "Optional Zotero Library (AI-Guided Setup)",
      src4_d: "Works smoothly with plain PDF folders even if you never use Zotero; if you want 1-click PDF page jumps from the drawer, your AI assistant guides setup and binds your library automatically.",
      src5_t: "Personal Translations & Lecture Notes",
      src5_d: "Add your own translations or study notes and view them side by side with the original edition by page anchor.",
      src6_t: "Open Contemporary Philosophy Papers",
      src6_d: "Searches open-access philosophy repositories (PhilArchive) to bring recent scholarly discussions into your research notes.",
      feat_title: "More than preventing fabricated quotes: a lasting way to do humanities research",
      feat1_t: "Organize long-term inquiry around real questions",
      feat1_d: "Focus closely on a single thinker or search across multiple philosophers to track arguments and tensions in one evolving note.",
      feat2_t: "Original texts and translations side by side, with clean note layers",
      feat2_d: "Look up one standard page number to see the original text, translation, and separated author, editorial, and translator notes together.",
      feat3_t: "Verified quotes and unverified leads clearly separated by color",
      feat3_d: "Every direct quote is checked word for word against your local books; unchecked leads remain highlighted so nothing slips through.",
      feat4_t: "Click any citation for a 4-layer source drawer; all files stay on your disk",
      feat4_d: "Every update produces a self-contained HTML page with a slide-over primary-source verification drawer and one-click citation copy (Short / Chinese Humanities / Chicago / GB/T 7714 / BibTeX), backed by plain-text Obsidian-ready files with zero lock-in.",
      stance_title: "Why We Built This",
      stance_p1: "Letting AI assist humans in more effective original thinking and inquiry.",
      dev_title: "Optional: Manual Command-Line Usage",
      dev_lead: "If you already sent the message above to your AI assistant, you can skip this section. Provided for developers who prefer running commands directly.",
      dev_toggle: "Show command-line examples (developers only)",
      cmd1_t: "Init & Ingest",
      cmd2_t: "Topic Ledger & Cross-Search",
      cmd3_t: "HTML Render & Verify",
      footer_copy: "© 2026 Eunofield · ScholarEngine (PolyForm Noncommercial 1.0.0)",
      footer_demo: "Sample Research Note",
      footer_skill: "AI Protocol (SKILL.md)",
      support_sec_title: "Free Access & Support",
      support_sec_body: "This project is free to use with no paywalls (for personal and noncommercial use), so that cost does not get in the way of thinking, learning, or creative work. If you find it helpful, please share it with others. Any support or sponsorship is genuinely appreciated: it helps the author continue developing and maintaining quality work so that more people can benefit.",
      share_sec_cta: "Share with Friends",
      support_sec_cta: "Support →",
    },
  };

  const zhDefaults = {};
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    zhDefaults[el.getAttribute("data-i18n")] = el.textContent;
  });
  const zhAriaDefaults = {};
  document.querySelectorAll("[data-aria-i18n]").forEach((el) => {
    zhAriaDefaults[el.getAttribute("data-aria-i18n")] = el.getAttribute("aria-label") || "";
  });
  const metaDescEl = document.querySelector('meta[name="description"]');
  const zhMetaDesc = metaDescEl ? metaDescEl.getAttribute("content") || "" : "";

  const zhTitle = document.title;
  const enTitle = "ScholarEngine · AI Research Workbench for Humanities & Philosophy";
  const promptZh = document.getElementById("agent-prompt-text")?.textContent || "";
  const promptEn =
    "Please read AGENTS.md and skills/scholar-research/SKILL.md in https://github.com/eunofield/scholar-engine, clone and initialize ScholarEngine locally, and run `uv run scholar doctor --json` to check core tools and optional companions (Obsidian, Zotero 7, PDF parser, cross-lingual search). Then use a plain-language multi-select prompt to tell me what is ready vs. optional (always allowing 'Skip all and start researching now') and set up only what I choose. When assisting with my philosophy or humanities research: start a problem ledger under vault/topics/, mark any unindexed citation as [待核验: ...], verify all indexed [@work_key#anchor] quotes with scholar fetch and scholar topic-verify before citing, and run scholar render after each update to produce an offline HTML reading page.";

  const STORAGE_KEY = "scholar_engine_site_lang";

  function detectPreferredLang() {
    const langs = Array.isArray(navigator.languages) && navigator.languages.length
      ? navigator.languages
      : [navigator.language || ""];
    for (const item of langs) {
      if (String(item || "").toLowerCase().startsWith("zh")) {
        return "zh";
      }
    }
    return "en";
  }

  function applyLang(lang, persist = true) {
    const target = lang === "en" ? "en" : "zh";
    document.documentElement.lang = target === "en" ? "en" : "zh-Hans";
    document.title = target === "en" ? enTitle : zhTitle;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (target === "en" && I18N.en[key]) {
        el.textContent = I18N.en[key];
      } else if (zhDefaults[key]) {
        el.textContent = zhDefaults[key];
      }
    });
    if (metaDescEl) {
      metaDescEl.setAttribute("content", target === "en" ? I18N.en.meta_desc : zhMetaDesc);
    }
    document.querySelectorAll("[data-aria-i18n]").forEach((el) => {
      const key = el.getAttribute("data-aria-i18n");
      if (target === "en" && I18N.en[key]) {
        el.setAttribute("aria-label", I18N.en[key]);
      } else if (zhAriaDefaults[key]) {
        el.setAttribute("aria-label", zhAriaDefaults[key]);
      }
    });
    const promptEl = document.getElementById("agent-prompt-text");
    if (promptEl) {
      promptEl.textContent = target === "en" ? promptEn : promptZh;
    }
    document.querySelectorAll(".lang-option").forEach((btn) => {
      const active = btn.getAttribute("data-lang") === target;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    document.querySelectorAll('a[href^="https://eunofield.com/support"]').forEach((a) => {
      a.setAttribute("href", target === "zh" ? "https://eunofield.com/support?lang=zh" : "https://eunofield.com/support?lang=en");
    });
    const navToggle = document.getElementById("nav-toggle");
    const siteHeader = document.getElementById("site-header");
    if (navToggle && siteHeader) {
      const isOpen = siteHeader.classList.contains("nav-open");
      navToggle.setAttribute("aria-label", target === "en" ? (isOpen ? "Close navigation menu" : "Open navigation menu") : (isOpen ? "收起导航菜单" : "展开导航菜单"));
    }
    if (persist) {
      try {
        localStorage.setItem(STORAGE_KEY, target);
      } catch {
        // Ignore storage restrictions
      }
    }
  }

  document.querySelectorAll(".lang-option").forEach((btn) => {
    btn.addEventListener("click", () => applyLang(btn.getAttribute("data-lang"), true));
  });

  const params = new URLSearchParams(window.location.search);
  const qLang = params.get("lang");
  let savedLang = null;
  try {
    savedLang = localStorage.getItem(STORAGE_KEY);
  } catch {
    savedLang = null;
  }
  if (qLang === "en" || qLang === "zh") {
    applyLang(qLang, true);
  } else if (savedLang === "en" || savedLang === "zh") {
    applyLang(savedLang, false);
  } else {
    applyLang(detectPreferredLang(), false);
  }

  const header = document.getElementById("site-header");
  if (header) {
    const onScroll = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    const navToggle = document.getElementById("nav-toggle");
    const primaryNav = document.getElementById("primary-nav");
    if (navToggle && primaryNav) {
      const setNavOpen = (open) => {
        header.classList.toggle("nav-open", open);
        navToggle.setAttribute("aria-expanded", String(open));
        const isEn = document.documentElement.lang === "en";
        navToggle.setAttribute("aria-label", isEn ? (open ? "Close navigation menu" : "Open navigation menu") : (open ? "收起导航菜单" : "展开导航菜单"));
      };
      navToggle.addEventListener("click", (e) => {
        e.stopPropagation();
        setNavOpen(!header.classList.contains("nav-open"));
      });
      primaryNav.addEventListener("click", (e) => {
        if (e.target && e.target.closest("a")) setNavOpen(false);
      });
      document.addEventListener("click", (e) => {
        if (header.classList.contains("nav-open") && !header.contains(e.target)) {
          setNavOpen(false);
        }
      });
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && header.classList.contains("nav-open")) {
          setNavOpen(false);
          navToggle.focus();
        }
      });
      window.addEventListener("resize", () => {
        if (window.innerWidth > 820 && header.classList.contains("nav-open")) {
          setNavOpen(false);
        }
      });
    }
  }

  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.dataset.origLabel = btn.textContent;
    btn.addEventListener("click", async () => {
      const target = document.getElementById(btn.getAttribute("data-copy-target"));
      if (!target) return;
      const text = target.textContent.trim();
      let copied = false;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
          copied = true;
        }
      } catch {
        copied = false;
      }
      if (!copied) {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.className = "sr-only";
        document.body.appendChild(ta);
        ta.select();
        try {
          copied = document.execCommand("copy");
        } catch {
          copied = false;
        }
        document.body.removeChild(ta);
      }
      if (copied) {
        const isEn = document.documentElement.lang === "en";
        const key = btn.getAttribute("data-i18n");
        btn.textContent = isEn ? "Copied ✓" : "已复制 ✓";
        if (btn._copyTimer) clearTimeout(btn._copyTimer);
        btn._copyTimer = setTimeout(() => {
          const curEn = document.documentElement.lang === "en";
          btn.textContent = (curEn && key && I18N.en[key]) ? I18N.en[key] : (zhDefaults[key] || btn.dataset.origLabel);
          btn._copyTimer = null;
        }, 1600);
      }
    });
  });

  const shareFeedback = document.getElementById("share-feedback");
  document.querySelectorAll("[data-share-trigger]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const isEn = document.documentElement.lang === "en";
      const text = isEn
        ? "Check out ScholarEngine (by Eunofield): an AI research workbench for humanities and philosophy with primary-source verification, free for personal & noncommercial use: https://scholar.eunofield.com"
        : "推荐《学术引擎 · ScholarEngine》（Eunofield 晴旷之野）：面向人文与哲学研究的 AI 协作工作台，支持多版本原典对照与逐字引文核验，个人及非商业使用免费：https://scholar.eunofield.com";
      let copied = false;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
          copied = true;
        }
      } catch {
        copied = false;
      }
      if (!copied) {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.className = "sr-only";
        document.body.appendChild(ta);
        ta.select();
        try {
          copied = document.execCommand("copy");
        } catch {
          copied = false;
        }
        document.body.removeChild(ta);
      }
      if (btn.id !== "share-site-btn" && copied) {
        const key = btn.getAttribute("data-i18n");
        btn.textContent = isEn ? "Copied ✓" : "已复制 ✓";
        if (btn._shareTimer) clearTimeout(btn._shareTimer);
        btn._shareTimer = setTimeout(() => {
          const curEn = document.documentElement.lang === "en";
          btn.textContent = (curEn && I18N.en[key]) ? I18N.en[key] : (zhDefaults[key] || "分享");
          btn._shareTimer = null;
        }, 1600);
      }
      if (shareFeedback) {
        shareFeedback.textContent = copied
          ? (isEn ? "Copied share note; feel free to pass it along." : "已复制推荐语，欢迎分享。")
          : (isEn ? "Could not copy automatically; please share the page link." : "当前环境限制自动复制，可直接转发本页链接。");
      }
    });
  });
})();
