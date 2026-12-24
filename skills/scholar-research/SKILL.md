---
name: scholar-research
description: Primary-source philological research, scholar corpus onboarding, parallel edition lookup, and deterministic quote verification via ScholarEngine CLI.
---

# ScholarEngine Research & Onboarding Skill

Use the `scholar` CLI (with `--json` for structured reads) for all corpus operations. Keep context minimal; read `references/` only when needed.

## Mode 0: First-Run Companion Tool Probe & Interactive Recommendation

Run once after cloning/initializing ScholarEngine (or whenever the user asks about Obsidian, Zotero, PDFs, or environment setup):

1. Run `uv run scholar doctor --json` to inspect core tools (`python`, `uv`, `git`) and optional companions (`obsidian`, `zotero`, `mineru_pdf`, `semantic_vec`).
2. Never assume the user already knows Obsidian or Zotero, and **never** install external apps silently.
3. If `recommended_prompt_needed` is `true`, present an interactive multi-select / confirmation dialog (using the agent's native selection prompt if available, or a clear numbered checklist otherwise) summarizing what is already installed vs. optional in plain humanities language, and **always include an option to skip all and start researching right away** (since `scholar render` offline HTML and `raw_drop/` already work standalone).
4. Configure only the items the user selects by following `references/onboarding-sop.md` (Section 4).

## Mode A: Scholar Onboarding (`配置学者 X`)

1. Run `uv run scholar init {scholar_id} --json` to probe `registry/sources.yaml` (Tier 1/2) and local Zotero 7. (For instant cold-start onboarding with public-domain texts, run `uv run scholar preset list` and `uv run scholar preset install {preset_id}`.)
2. Present the tiered edition inventory to the user:
   - **Tier A (`critical_open`)**: Auto-ingested from Git TEI-XML / KRP.
   - **Tier B (`private_authoritative`)**: Ask user to place copyrighted editions / modern translations in `scholars/{scholar_id}/raw_drop/` and configure `manifest.yaml`.
   - **Zotero 7 is strictly optional**: Never force non-Zotero users to install it or ask them to look up 8-character `zotero_item_key` values manually; follow the 3-branch AI-assisted Zotero co-setup protocol in `references/onboarding-sop.md`.
3. Run `uv run scholar ingest {scholar_id}` and `uv run scholar qa {scholar_id}`.
4. Report `qa_report.md` metrics (passage count, anchor coverage, footnote count by layer, missing editions). Declare the scholar workspace ready only after QA passes (or the user explicitly approves warnings).
- Detailed steps: read `references/onboarding-sop.md`.

## Mode B: Primary-Source Research & Verification

1. **Check compounding notes first**: Search `vault/` for existing verified notes on the topic before re-querying raw sources.
2. **Multilingual query expansion**: Read `scholars/{scholar_id}/manifest.yaml` (`term_glossary`) and search using both original-language terms and Chinese/English equivalents via:
   - `uv run scholar toc {scholar_id} --work-key {work_key} --depth 2`
   - `uv run scholar search {scholar_id} "{query}" --mode fts --expand-terms --category core_treatise --json` (uses `--core-first` by default and auto-expands via `term_glossary` when `--expand-terms` is passed; Traditional/Simplified Chinese normalization is built in via pure-Python OpenCC)
3. **Gather evidence before synthesizing (PaperQA discipline)**:
   - Call `uv run scholar fetch {scholar_id} --work-key {work_key} --anchor {anchor} --all-editions --window 1 --json` to inspect full parallel passages, layered notes, and formatted `citations` (`short`, `zh_humanities`, `chicago`, `gbt7714`, `bibtex`).
   - Evaluate supporting passages and counter-evidence before drafting.
4. **Strict four-layer separation**: In your answer, explicitly distinguish:
   - 【原典正文】 (`passages.text_raw`)
   - 【作者原注】 (`notes.note_layer == "authorial"`)
   - 【编者/校勘/译者注】 (`apparatus` / `editorial` / `translator`) — never attribute translator or apparatus notes to the author.
   - 【综合阐释】 (your own synthesis — must be **self-contained**: explain every required concept, distinction, premise, and competing view clearly in-text before citing, passing the "delete-all-references" test rather than outsourcing explanation to "see X" parentheticals)
5. **Mandatory deterministic verification gate**:
   - Mark all direct quotes inline as `「直接引文」[@work_key#canonical_anchor]`.
   - Write the draft to a temporary file and run `uv run scholar verify {scholar_id} {tmp_draft.md}`.
   - If any item returns `FAIL`, re-fetch the primary text and fix the draft until exit code is `0`. Note that bare anchors without direct quotations return `ANCHOR_ONLY` (distinct from verbatim `PASS`). Never deliver unverified quotes.
6. **Compound into Wiki**: When appropriate, ask the user whether to run `uv run scholar compile {scholar_id} --topic {slug} --from {tmp_draft.md}` to persist the verified note into `vault/`.
- Detailed steps & citation schemes: read `references/research-sop.md` and `references/citation-schemes.md`.

## Mode C: Problem-Driven Cross-Scholar Research (`以问题为线索`)

1. Initialize a Question Ledger under `vault/topics/{topic_slug}/ledger.md`:
   - `uv run scholar topic-init {topic_slug} --question "{核心研究问题}"`
2. Run federated search across all ingested scholar databases (ranked via scale-invariant cross-scholar RRF):
   - `uv run scholar cross-search "{query}" --mode fts --expand-terms --category core_treatise --json` (supports `--work-key`, `--category`, `--expand-terms`, `--core-first/--no-core-first`)
   - For secondary literature discovery (SEP index / PhilArchive OAI-PMH), run `uv run scholar discover "{query}" --source all --json` and keep all hits flagged `[待核验: ...]` until primary texts are ingested locally.
3. Draft across multiple thinkers, tagging verified primary quotes as `「原文」[@work_key#anchor]` and unverified secondary leads/hypotheses explicitly as `[待核验: 具体线索]`.
4. Run dual-track verification before delivery:
   - `uv run scholar topic-verify {draft.md}` (routes every `[@work_key#anchor]` to its scholar DB and separately audits all `[待核验: ...]` leads).
5. Render an offline academic HTML reading page on demand:
   - `uv run scholar render vault/topics/{topic_slug}/ledger.md` (generates a single-file `.html` with ToC sidebar, clickable citation capsules, slide-over 4-layer primary-source drawer, 5-format citation copy with saved style preference, clickable `[待核验]` explanation popovers, and `? 徽章说明` dual-track legend).
