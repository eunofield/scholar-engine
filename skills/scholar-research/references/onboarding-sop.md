# Onboarding SOP: Configuring a New Scholar Workspace

1. **Initialize Workspace**
   - Run `uv run scholar init {scholar_id} --json`.
   - Inspect matched Tier 1 open corpora (Perseus Greek/Latin, First1KGreek, KRP, DTA) and `zotero_local_api_available` status.
2. **Author `scholars/{scholar_id}/manifest.yaml`**
   - Reference `scholars/_template/plato_sample.yaml` for full schema (`schema_version: "2.2"`) conventions.
   - Group all editions of the same logical work under the same `work_key` (e.g., `plato:republic`) so `anchor_map` aligns them automatically.
   - Optionally set `work_category` (`core_treatise`, `minor_work`, `lectures`, `correspondence`, `nachlass`, `secondary`) and `work_priority` (`1–100`) so canonical treatises rank above lectures or Nachlass during retrieval.
   - Optionally fill `biblio` (`title_orig`, `title_zh`, `author_en`, `author_zh`, `nationality_zh`, `translator`, `editor`, `publisher`, `place`, `year`, `journal`, `volume`, `issue`, `pages`, `doi`) so `scholar fetch` and HTML drawers format publication-grade citations without exposing internal `edition_id`s.
   - For `mineru_pdf` sources, tighten `margin_anchor_regex` to the work's valid page/section range to avoid false anchor captures.
   - Add core philosophical terms and translation variants to `term_glossary`.
3. **Collect Private Copyrighted Editions (Tier B)**
   - Inform the user which volumes lack open critical editions and ask them to drop PDFs or Markdown files into `scholars/{scholar_id}/raw_drop/`.
4. **Zero-Jargon Zotero 7 Co-Setup (Optional)**
   - **Principle**: Never assume the user knows what Zotero is, and never ask the user to look up ports or 8-character `zotero_item_key` IDs manually.
   - **Branch A — User does not use Zotero and prefers plain folders**:
     - Reassure them Zotero is completely optional; keep `raw_drop/` workflow and leave `zotero_item_key: null` without blocking onboarding.
   - **Branch B — Zotero is installed on the machine (`zotero_local_api_available: false` or `true`)**:
     - Check whether `/Applications/Zotero.app` (macOS) or local Zotero data directory exists.
     - If `zotero_local_api_available` is `false`, ask the user to open Zotero and toggle one setting in plain words: *Zotero → Settings/Preferences → Advanced → check "Allow other applications on this computer to communicate with Zotero"*.
     - Once the local API responds on `http://127.0.0.1:23119/api/users/0/`, the Agent queries `/collections` and `/items` directly to auto-discover `zotero_collection_name` and matching 8-character `zotero_item_key` values, then writes them into `manifest.yaml` automatically so `scholar fetch` and HTML drawers include 1-click `zotero://open-pdf/...?page=N` links.
   - **Branch C — User has never used Zotero and wants to try it**:
     - Briefly explain in plain language: Zotero is a free, open-source reference manager that turns your PDF library into clickable exact-page jumps inside ScholarEngine.
     - Only after user confirmation, help install it (e.g., `brew install --cask zotero` on macOS or guiding download from `https://www.zotero.org/download/`), guide adding PDFs + toggling the Advanced local API checkbox, and then auto-configure `manifest.yaml` as in Branch B.
5. **Ingest & Run QA Gate**
   - Run `uv run scholar ingest {scholar_id}` (add `--with-vec` if optional `vec` dependencies are installed).
   - Run `uv run scholar qa {scholar_id}` and inspect `scholars/{scholar_id}/qa_report.md`.
   - Check that `anchor_coverage >= min_anchor_coverage`, `empty_passage_ratio <= max_empty_passage_ratio`, and footnotes are cleanly separated from passages.
6. **Sign-Off**
   - Present the QA summary and list any missing editions. Proceed to research only after QA passes or the user explicitly acknowledges any warnings.
