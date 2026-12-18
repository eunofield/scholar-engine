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
4. **Zero-Jargon Companion Tools Co-Setup (Driven by `scholar doctor --json`)**
   - **Principle**: Never assume the user knows what Obsidian, Zotero, MinerU, or vector embeddings are, and never ask the user to look up ports or 8-character `zotero_item_key` IDs manually. Always let the user skip everything and start immediately.
   - **Interactive Recommendation Pattern** (after running `uv run scholar doctor --json`):
     - Use the assistant's native multi-select question UI (or a clear numbered checklist) explaining each missing/unconfigured item in 1 plain sentence:
       - **Obsidian**（免费双链知识库：直接打开 `vault/` 目录看笔记关系图谱；不装也能直接看网页版）
       - **Zotero 7**（免费文献管理：支持从阅读抽屉一键跳回本地 PDF 具体页码；不装也能把 PDF 直接丢进 `raw_drop/`）
       - **MinerU PDF 解析**（`uv sync --extra pdf`：仅在需要导入扫描版 PDF 专著/译本时安装）
       - **本地跨语种语义检索**（`uv sync --extra vec`：可选增强，默认 FTS5 全文检索已开箱可用）
       - **先都不装，直接开始研究**
   - **Obsidian Co-Setup (3 Branches)**:
     - **Branch A — User skips Obsidian**: Reassure them Obsidian is 100% optional; `scholar render` offline HTML pages cover daily reading and 4-layer citation inspection completely.
     - **Branch B — Obsidian is installed (`installed: true`, `vault_initialized: false`)**: Give 1-sentence GUI guidance (*打开 Obsidian → 点击「打开本地仓库 / Open folder as vault」→ 选中项目内的 `vault` 文件夹*) and note that `vault/.obsidian/` is already `.gitignore`d and `[[wikilinks]]` + YAML Frontmatter work out of the box.
     - **Branch C — User wants Obsidian installed from scratch**: Explain in 1 plain sentence what Obsidian adds (a free local Markdown vault for long-term cross-topic knowledge graphs), and only upon user confirmation assist installation (`brew install --cask obsidian` on macOS or `https://obsidian.md/download`), then complete Branch B.
   - **Zotero 7 Co-Setup (3 Branches)**:
     - **Branch A — User skips Zotero**: Keep `raw_drop/` workflow and leave `zotero_item_key: null` without blocking onboarding.
     - **Branch B — Zotero is installed (`installed: true`, `local_api_ready: false` or `true`)**:
       - If `local_api_ready` is `false`, ask the user to toggle one setting in plain words: *Zotero → Settings/Preferences → Advanced → check "Allow other applications on this computer to communicate with Zotero"*.
       - Once `http://127.0.0.1:23119/api/users/0/` responds, the Agent queries `/collections` and `/items` directly to auto-discover `zotero_collection_name` and matching 8-character `zotero_item_key` values, then writes them into `manifest.yaml` automatically so `scholar fetch` and HTML drawers include 1-click `zotero://open-pdf/...?page=N` links.
     - **Branch C — User has never used Zotero and wants to try it**:
       - Explain in 1 plain sentence what Zotero adds, and only after user confirmation help install it (`brew install --cask zotero` on macOS or `https://www.zotero.org/download/`), guide toggling the Advanced local API checkbox, and auto-configure `manifest.yaml` as in Branch B.
   - **MinerU (`pdf`) & Semantic (`vec`)**:
     - Run `uv sync --extra pdf` or `uv sync --extra vec` only when explicitly selected by the user.
5. **Ingest & Run QA Gate**
   - Run `uv run scholar ingest {scholar_id}` (add `--with-vec` if optional `vec` dependencies are installed).
   - Run `uv run scholar qa {scholar_id}` and inspect `scholars/{scholar_id}/qa_report.md`.
   - Check that `anchor_coverage >= min_anchor_coverage`, `empty_passage_ratio <= max_empty_passage_ratio`, and footnotes are cleanly separated from passages.
6. **Sign-Off**
   - Present the QA summary and list any missing editions. Proceed to research only after QA passes or the user explicitly acknowledges any warnings.
