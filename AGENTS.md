# ScholarEngine Agent Entry Point

This repository uses the **Core CLI + Lightweight SKILL.md** paradigm (no heavy MCP server schema bloat).

- **Primary Skill**: Read `skills/scholar-research/SKILL.md` before onboarding a scholar or conducting primary-source research.
- **CLI Entrypoint**: Always invoke commands via `uv run scholar <subcommand>` (pass `--json` for machine-readable output).
- **Architecture Redlines**:
  - Do not introduce GROBID, PageIndex, MyCapytain, CLTK 2.0 LLM lemmatization, or PaperQA2 as package dependencies.
  - Never deliver primary-source quotations in long-form research drafts without passing `uv run scholar verify`.
  - Strictly preserve four-layer separation between primary text, authorial notes, editorial/apparatus/translator notes, and synthesis.
  - **Self-Contained Argumentation & Attribution-Only Citation**: Every concept, distinction, premise, or criticized position needed in a synthesis draft must be explained clearly and independently in the body text (passing the "delete-all-references" test). Never outsource explanation to black-box "see X" citations; explain first, then cite to credit prior work, prevent strawmen, and map scholarly dialogue.
