# ScholarEngine Skill Packaging & Offline Intake Guide

Standard engineering pattern for building new humanities research, writing, or review skills under `ScholarEngine/skills/` (synthesized from `ScholarEngine`'s **Core CLI + Lightweight `SKILL.md`** architecture and corpus-calibrated checker patterns).

## 1. Skill Anatomy

Every new skill under `skills/<skill-name>/` should keep `SKILL.md` lean and delegate deterministic work to CLI/Python scripts:

```text
skills/<skill-name>/
├── SKILL.md                  # Routing, modes, four-layer separation & verification redlines
├── references/               # Loaded on demand (citation schemes, checklists, schemas)
├── scripts/                  # Optional zero-dependency Python 3.11+ checkers (ERROR/WARN/NOTE)
└── assets/                   # Optional offline single-file HTML intake form (zero-tech UX)
```

## 2. Non-Negotiable ScholarEngine Redlines

1. **Deterministic Verification Gate**: Never deliver primary-source quotations in long-form drafts without passing `uv run scholar verify` (single-scholar) or `uv run scholar topic-verify` (cross-scholar).
2. **Strict Four-Layer Separation**: Keep 【原典正文】, 【作者原注】, 【编者/校勘/译者注】, and 【综合阐释】 separated at all times.
3. **Zero Fabrication (`[待核验]` / `[TODO]` Discipline)**: Unverified secondary leads, missing page anchors, or absent textual parallels stay explicitly tagged `[待核验: ...]` and are summarized in the delivery report rather than smoothed over.
4. **Zero-Tech Humanities UX (Offline Intake Pattern)**: When building a skill aimed at external humanities scholars without command-line familiarity, pair it with an optional offline single-file `assets/intake_form.html` (auto-saved in `localStorage`, 4–5 required fields + collapsible optional fields, exporting a clean JSON brief for the agent) so users never have to hand-edit YAML or JSON.

## 3. Delivery Report (`report.md`) Convention

When a skill produces a research memo, paper section, or comparative synthesis, optionally accompany it with a concise `report.md` containing:
- **Claim ↔ Primary-Source Map** (each substantive interpretive claim linked to its verified `[@work_key#anchor]`),
- **Verification Gate Summary** (`scholar verify` / `topic-verify` counts: `PASS`, `ANCHOR_ONLY`, `FAIL`),
- **Unresolved `[待核验]` / `[TODO]` Inventory** and open scholarly questions,
- **Scope & Counter-Evidence Notes** (limitations or rival readings intentionally deferred).
