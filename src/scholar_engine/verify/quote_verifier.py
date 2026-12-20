"""Deterministic quote and canonical anchor verifier powered by rapidfuzz."""

from __future__ import annotations

import difflib
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz

from scholar_engine.db.normalize import normalize_anchor, normalize_text
from scholar_engine.db.store import CorpusStore


_QUOTED_CITE_RE = re.compile(
    r"(?:「([^」]+)」|“([^”]+)”|\"([^\"]+)\")"
    r"\s*(?:[，,。；;：:—–\-\s]*(?:[（(]\s*(?:参见|参看|见|详见|cf\.?|see|e\.g\.?)?\s*)?)?"
    r"\[@([^\]#]+)#([^\]]+)\](?:\s*[）)])?"
)
_BLOCKQUOTE_TAIL_RE = re.compile(
    r"^(.+?)\s*(?:[（(]\s*(?:参见|参看|见|详见|cf\.?|see)?\s*)?\[@([^\]#]+)#([^\]]+)\]\s*[）)]?\s*$"
)
_BARE_CITE_RE = re.compile(r"\[@([^\]#]+)#([^\]]+)\]")
_WS_COMPACT_RE = re.compile(r"\s+")


@dataclass(slots=True)
class CitationClaim:
    line_num: int
    work_key: str
    anchor: str
    quote: str | None


@dataclass(slots=True)
class VerificationItem:
    line_num: int
    work_key: str
    anchor: str
    quote: str | None
    status: str  # "PASS", "ANCHOR_ONLY", "WARN", "FAIL"
    score: float | None
    matched_edition: str | None
    reason: str
    diff: str | None = None


def extract_citations(markdown_text: str) -> list[CitationClaim]:
    """Extract inline quotes, single/multi-line blockquotes, and bare [@work_key#anchor] claims."""
    claims: list[CitationClaim] = []
    lines = markdown_text.splitlines()
    bq_buf: list[tuple[int, str]] = []

    def _flush_blockquote() -> None:
        if not bq_buf:
            return
        start_line = bq_buf[0][0]
        joined = " ".join(txt for _, txt in bq_buf).strip()
        bq_buf.clear()
        m_bq = _BLOCKQUOTE_TAIL_RE.match(joined)
        if m_bq:
            claims.append(
                CitationClaim(
                    line_num=start_line,
                    work_key=m_bq.group(2).strip(),
                    anchor=m_bq.group(3).strip(),
                    quote=m_bq.group(1).strip(),
                )
            )

    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith(">"):
            bq_buf.append((lineno, stripped.lstrip(">").strip()))
            continue
        _flush_blockquote()

        consumed_spans: list[tuple[int, int]] = []

        # 1. Inline quoted citations (allowing optional punctuation / parenthetical connectors)
        for m in _QUOTED_CITE_RE.finditer(line):
            quote = (m.group(1) or m.group(2) or m.group(3) or "").strip()
            work_key = m.group(4).strip()
            anchor = m.group(5).strip()
            claims.append(
                CitationClaim(line_num=lineno, work_key=work_key, anchor=anchor, quote=quote)
            )
            consumed_spans.append(m.span())

        # 2. Remaining bare [@work_key#anchor] references
        for m in _BARE_CITE_RE.finditer(line):
            start, end = m.span()
            if any(cs <= start and end <= ce for cs, ce in consumed_spans):
                continue
            claims.append(
                CitationClaim(
                    line_num=lineno,
                    work_key=m.group(1).strip(),
                    anchor=m.group(2).strip(),
                    quote=None,
                )
            )

    _flush_blockquote()
    return claims


def _short_diff(quote: str, source_text: str) -> str:
    diff_lines = list(
        difflib.unified_diff(
            [source_text[:240]],
            [quote[:240]],
            fromfile="corpus",
            tofile="draft",
            lineterm="",
        )
    )
    return "\n".join(diff_lines)


def verify_single_claim(
    store: CorpusStore,
    scholar_id: str,
    claim: CitationClaim,
    *,
    pass_threshold: float = 90.0,
    warn_threshold: float = 78.0,
) -> VerificationItem:
    """Verify a single CitationClaim against a scholar's CorpusStore."""
    _, norm_keys = normalize_anchor(claim.anchor, fallback_section_granularity=True)
    editions = store.fetch_anchor_passages(
        scholar_id=scholar_id,
        work_key=claim.work_key,
        anchor=claim.anchor,
        all_editions=True,
        window=1,  # Include ±1 adjacent passages to tolerate cross-paragraph splits
    )

    if not editions or not norm_keys:
        return VerificationItem(
            line_num=claim.line_num,
            work_key=claim.work_key,
            anchor=claim.anchor,
            quote=claim.quote,
            status="FAIL",
            score=0.0 if claim.quote else None,
            matched_edition=None,
            reason=f"Anchor '{claim.anchor}' not found for work '{claim.work_key}'.",
        )

    if not claim.quote:
        return VerificationItem(
            line_num=claim.line_num,
            work_key=claim.work_key,
            anchor=claim.anchor,
            quote=None,
            status="ANCHOR_ONLY",
            score=None,
            matched_edition=editions[0]["edition_id"],
            reason="Anchor verified in corpus (no direct quotation to compare).",
        )

    best_score = -1.0
    best_edition: str | None = None
    best_source_text = ""

    for ed in editions:
        lang = ed["language"]
        joined_raw = " ".join(p["text_raw"] for p in ed["passages"])
        joined_norm = normalize_text(joined_raw, lang, for_fts=False)
        quote_norm = normalize_text(claim.quote, lang, for_fts=False)

        score_raw = float(fuzz.partial_ratio(claim.quote, joined_raw))
        score_norm = float(fuzz.partial_ratio(quote_norm, joined_norm)) if quote_norm else 0.0
        score = max(score_raw, score_norm)

        # Short-quote guard: prevent fuzz.partial_ratio from giving false PASS on altered short strings
        quote_compact = _WS_COMPACT_RE.sub("", quote_norm)
        joined_compact = _WS_COMPACT_RE.sub("", joined_norm)
        if len(quote_compact) < 12:
            if quote_compact and (quote_compact in joined_compact or claim.quote in joined_raw):
                score = 100.0
            else:
                cap = 85.0 if len(quote_compact) < 6 else 89.0
                score = min(score, cap)

        if score > best_score:
            best_score = score
            best_edition = ed["edition_id"]
            best_source_text = joined_raw

    best_score = round(best_score, 2)
    if best_score >= pass_threshold:
        return VerificationItem(
            line_num=claim.line_num,
            work_key=claim.work_key,
            anchor=claim.anchor,
            quote=claim.quote,
            status="PASS",
            score=best_score,
            matched_edition=best_edition,
            reason="Quotation verified against primary text.",
        )
    if best_score >= warn_threshold:
        return VerificationItem(
            line_num=claim.line_num,
            work_key=claim.work_key,
            anchor=claim.anchor,
            quote=claim.quote,
            status="WARN",
            score=best_score,
            matched_edition=best_edition,
            reason="Minor discrepancy detected (punctuation/OCR/paraphrase); review diff.",
            diff=_short_diff(claim.quote, best_source_text),
        )
    return VerificationItem(
        line_num=claim.line_num,
        work_key=claim.work_key,
        anchor=claim.anchor,
        quote=claim.quote,
        status="FAIL",
        score=best_score,
        matched_edition=best_edition,
        reason=f"Quotation mismatch (similarity {best_score} < {warn_threshold}).",
        diff=_short_diff(claim.quote, best_source_text),
    )


def verify_draft(
    store: CorpusStore,
    scholar_id: str,
    draft_path: Path,
    *,
    pass_threshold: float = 90.0,
    warn_threshold: float = 78.0,
) -> dict[str, Any]:
    """Deterministically verify every anchor and direct quotation in a Markdown draft."""
    text = Path(draft_path).read_text(encoding="utf-8")
    claims = extract_citations(text)
    items = [
        verify_single_claim(
            store,
            scholar_id,
            c,
            pass_threshold=pass_threshold,
            warn_threshold=warn_threshold,
        )
        for c in claims
    ]

    pass_count = sum(1 for i in items if i.status == "PASS")
    anchor_only_count = sum(1 for i in items if i.status == "ANCHOR_ONLY")
    warn_count = sum(1 for i in items if i.status == "WARN")
    fail_count = sum(1 for i in items if i.status == "FAIL")

    return {
        "scholar_id": scholar_id,
        "draft_path": str(draft_path),
        "total_claims": len(items),
        "passed": pass_count,
        "anchor_only": anchor_only_count,
        "warned": warn_count,
        "failed": fail_count,
        "ok": fail_count == 0,
        "items": [asdict(i) for i in items],
    }
