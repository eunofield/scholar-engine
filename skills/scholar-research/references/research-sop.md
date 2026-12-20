# Research & Philological Verification SOP

## 1. Evidence-First Workflow (PaperQA Discipline)

1. **Check `vault/` First**: Search `vault/concepts/` and `vault/scholars/` for verified notes before starting fresh retrieval.
2. **Navigate Structure**: Use `scholar toc {scholar_id} --work-key {work_key} --depth 2` to locate relevant books/chapters with zero LLM cost.
3. **Multilingual & Scope-Aware Search**:
   - Expand key concepts using `term_glossary` in `manifest.yaml` (e.g., `εἶδος` / `ἰδέα` + `理念` / `相` / `型相` / `理型`), or pass `--expand-terms` automatically.
   - Run `scholar search {scholar_id} "{term}" --mode fts --expand-terms --category core_treatise --json` (or `scholar cross-search "{term}" --expand-terms --work-key {work_key} --category core_treatise --json` across scholars; cross-scholar hits are ranked via scale-invariant cross-scholar RRF).
   - For secondary literature discovery, run `scholar discover "{term}" --source all --json` (SEP / PhilArchive) and keep results flagged `[待核验: ...]`.
   - Core treatises rank ahead of lectures, correspondence, Nachlass, and secondary literature by default (`--core-first`); pass `--no-core-first` or adjust `--category` when specifically surveying lectures or drafts.
4. **Parallel Fetch & Formatted Citations**:
   - Pull full context across all editions: `scholar fetch {scholar_id} --work-key {work_key} --anchor {anchor} --all-editions --window 1 --json`.
   - Inspect `notes.authorial`, `notes.apparatus`, `notes.editorial`, and `notes.translator` separately.
   - Use the returned `citations` dictionary (`short`, `zh_humanities`, `chicago`, `gbt7714`, `bibtex`) when preparing formal references.
5. **Draft with Machine-Readable Anchors**:
   - Format every direct quote as `「直接引文」[@work_key#canonical_anchor]` (or `"direct quote"[@work_key#canonical_anchor]`).
   - Mark any unindexed reference or secondary clue explicitly as `[待核验: 具体线索]`.
   - Clearly label 【原典正文】, 【作者原注】, 【编者/校勘/译者注】, and 【综合阐释】.

## 2. Mandatory Deterministic Verification & Offline Rendering

1. Save the draft to a temporary Markdown file (or `vault/topics/{slug}/ledger.md`).
2. Run `uv run scholar verify {scholar_id} {draft.md}` (or `uv run scholar topic-verify {ledger.md}` for cross-scholar ledgers):
   - **PASS** (similarity ≥ 90): direct quote verified against `text_raw` or `text_norm` (±1 passage window).
   - **ANCHOR_ONLY**: canonical anchor exists in corpus, no direct quotation attached to compare.
   - **WARN** (78–89): inspect unified diff for punctuation or OCR drift (including short-quote guard); tighten quote if needed.
   - **FAIL** (< 78 or missing anchor): exit code `1`. Re-fetch the passage and correct the draft until zero `FAIL`s remain.
3. Optional compounding: Run `uv run scholar compile {scholar_id} --topic {slug} --from {draft.md}` (re-runs `verify` automatically before writing to `vault/`).
4. Render offline verification reader: Run `uv run scholar render {ledger.md}` to generate a self-contained HTML page with interactive 4-layer primary-source drawer, 5-format citation switcher, and clickable `[待核验]` explanation popovers.
