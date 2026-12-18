# Standard Academic Citation Schemes Reference

| Scheme | Typical Scholars / Works | Format Examples | Normalization & Fallback Notes |
| --- | --- | --- | --- |
| `stephanus` | Plato (Burnet / OCT) | `2a`, `5d`, `327a1`, `514a` | Enable `fallback_section_granularity: true` so `327a1` aligns with `327a` in translations. |
| `bekker` | Aristotle (Bekker) | `1028a10`, `1094a1`, `1a1` | Strip brackets/spaces; `1028a10` also indexes `1028a` when fallback is enabled. |
| `krv_ab` | Kant (*Critique of Pure Reason*) | `A51/B75`, `B75`, `A80` | Preserve `A`/`B` prefix; tighten regex to avoid matching section letters. |
| `aa` | Kant (Akademie-Ausgabe) | `AA IV 421`, `IV:421` | Normalize volume Roman numeral + page number. |
| `sz` | Heidegger (*Sein und Zeit*) | `SZ 42`, `SZ 184` | Match `SZ` prefix + marginal pagination. |
| `krp` | Classical Chinese (Kanseki Repository) | `KR1h0004_001-1a:1` | Derived from `<pb:...>` folio marker + line number within folio; formats short notes as `《Title》anchor`. |
| `journal` | Academic journal articles (e.g., *PAS*, *J. Phil.*) | `p. 1`, `pp. 556–557` | Outputs Author-Year-Page inline short notes, quoted Chicago article titles, GB/T 7714 `[J]`, and `@article` BibTeX when `biblio` metadata is set. |
| `author-year-page` | Contemporary monographs & secondary collections | `p. 114`, `Fine 2021` | Use `mineru_postproc.page_offset` to map PDF physical page to printed page. |
