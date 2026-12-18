# Onboarding SOP: Configuring a New Scholar Workspace

1. **Initialize Workspace**
   - Run `uv run scholar init {scholar_id} --json`.
   - Inspect matched Tier 1 open corpora (Perseus Greek/Latin, First1KGreek, KRP, DTA) and local Zotero 7 availability.
2. **Author `scholars/{scholar_id}/manifest.yaml`**
   - Reference `scholars/_template/plato_sample.yaml` for full schema conventions.
   - Group all editions of the same logical work under the same `work_key` (e.g., `plato:republic`) so `anchor_map` aligns them automatically.
   - For `mineru_pdf` sources, tighten `margin_anchor_regex` to the work's valid page/section range to avoid false anchor captures.
   - Add core philosophical terms and translation variants to `term_glossary`.
3. **Collect Private Copyrighted Editions (Tier B)**
   - Inform the user which volumes lack open critical editions and ask them to drop PDFs or Markdown files into `scholars/{scholar_id}/raw_drop/`.
   - Optionally fill `zotero_item_key` (8-character key) to enable `zotero://open-pdf/...?page=N` deep links.
4. **Ingest & Run QA Gate**
   - Run `uv run scholar ingest {scholar_id}` (add `--with-vec` if optional `vec` dependencies are installed).
   - Run `uv run scholar qa {scholar_id}` and inspect `scholars/{scholar_id}/qa_report.md`.
   - Check that `anchor_coverage >= min_anchor_coverage`, `empty_passage_ratio <= max_empty_passage_ratio`, and footnotes are cleanly separated from passages.
5. **Sign-Off**
   - Present the QA summary and list any missing editions. Proceed to research only after QA passes or the user explicitly acknowledges any warnings.
