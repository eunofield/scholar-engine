"""Multilingual text normalization and citation anchor normalization."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from functools import lru_cache
from typing import Any


_PUNCT_RE = re.compile(r"[^\w\s\u4e00-\u9fff]+", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
_BRACKET_RE = re.compile(r"^[\[\]【】()（）\s]+|[\[\]【】()（）\s]+$")
_UNICODE_DASH_RE = re.compile(r"[–—−]")
_SECTION_FALLBACK_RE = re.compile(r"^(\d{1,4}[a-e])\d{1,2}$")
_PAGE_VAR_RE = re.compile(r"^pp?\.?(\d+)$")
_PREFIX_NUM_RE = re.compile(r"^([a-z]+\.?|\d+[a-z])(\d+)$")
_AA_RE = re.compile(
    r"^(?:aa\s*)?(i|ii|iii|iv|v|vi|vii|viii|ix|x|xi|xii|xiii|xiv|xv|xvi|xvii|xviii|xix|xx|[1-9]\d?)"
    r"\s*[:.,\s]\s*(\d{1,4})(?:\s*-\s*(\d{1,4}))?$",
    re.IGNORECASE,
)
_KRP_ID_DASH_RE = re.compile(r"[_:]")

_ROMAN_TO_ARABIC: dict[str, int] = {
    "i": 1,
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
    "vi": 6,
    "vii": 7,
    "viii": 8,
    "ix": 9,
    "x": 10,
    "xi": 11,
    "xii": 12,
    "xiii": 13,
    "xiv": 14,
    "xv": 15,
    "xvi": 16,
    "xvii": 17,
    "xviii": 18,
    "xix": 19,
    "xx": 20,
}
_ARABIC_TO_ROMAN: dict[int, str] = {v: k for k, v in _ROMAN_TO_ARABIC.items()}


def strip_diacritics(text: str) -> str:
    """Decompose Unicode via NFD and strip all combining marks (Mn)."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


@lru_cache(maxsize=8)
def _get_opencc(profile: str) -> Any:
    from opencc import OpenCC  # type: ignore[import-not-found]

    return OpenCC(profile)


def _try_opencc(text: str, profile: str = "t2s") -> str:
    try:
        return _get_opencc(profile).convert(text)
    except (ImportError, KeyError, OSError, ValueError):
        return text


def _tokenize_cjk_for_fts(text: str) -> str:
    """Space-separate CJK unigrams and append bigrams so FTS5 unicode61 hits Chinese terms."""

    def _expand(match: re.Match[str]) -> str:
        run = match.group(0)
        unigrams = list(run)
        bigrams = [run[i : i + 2] for i in range(len(run) - 1)]
        return " " + " ".join(unigrams + bigrams) + " "

    return _CJK_RUN_RE.sub(_expand, text)


def normalize_text(
    text: str,
    language: str = "en",
    *,
    lemma_map: Mapping[str, str] | None = None,
    opencc_profile: str | None = "t2s",
    for_fts: bool = True,
) -> str:
    """Normalize text by language family for FTS5 indexing and fuzzy verification.

    - grc / la: NFD diacritic stripping + lowercase + optional static lemma map.
    - de / en / fr: lowercase + punctuation normalization (graceful fallback without spaCy).
    - zh / lzh: OpenCC conversion (t2s by default) + CJK unigram/bigram expansion for FTS5.
    """
    lang = (language or "en").lower()
    if lang in ("grc", "la", "el"):
        norm = strip_diacritics(text).lower()
        norm = _PUNCT_RE.sub(" ", norm)
        tokens = norm.split()
        if lemma_map:
            tokens = [lemma_map.get(tok, tok) for tok in tokens]
        return " ".join(tokens)

    if lang in ("zh", "lzh", "zh-cn", "zh-tw"):
        norm = _try_opencc(text, opencc_profile or "t2s") if opencc_profile else text
        norm = unicodedata.normalize("NFKC", norm).lower()
        norm = _PUNCT_RE.sub(" ", norm)
        if for_fts:
            norm = _tokenize_cjk_for_fts(norm)
        return _WHITESPACE_RE.sub(" ", norm).strip()

    # Modern European languages (de, en, fr, etc.) and default fallback
    norm = unicodedata.normalize("NFKC", text).lower()
    norm = _PUNCT_RE.sub(" ", norm)
    return _WHITESPACE_RE.sub(" ", norm).strip()


def _append_unique(keys: list[str], value: str) -> None:
    if value and value not in keys:
        keys.append(value)


def _expand_range_key(key: str) -> list[str]:
    """Expand academic range anchors like 194b16-195b30, b237-238, 194b23-26, p.1-26."""
    if "-" not in key:
        return []
    parts = key.split("-", 1)
    if len(parts) != 2:
        return []
    left, right = parts[0].strip(), parts[1].strip()
    if not left or not right:
        return []
    # Skip KRP folio identifiers such as kr1h0004_001-1a:1
    if _KRP_ID_DASH_RE.search(left) or _KRP_ID_DASH_RE.search(right):
        return []

    expanded = [left]
    if right.isdigit():
        m_left = _PREFIX_NUM_RE.match(left)
        if m_left:
            prefix, start_num = m_left.group(1), m_left.group(2)
            # Distinguish shortened end digits (194b23-26 -> 194b26) from full end digits (b237-238 -> b238)
            if len(right) < len(start_num) and prefix[-1].isdigit():
                rebuilt = f"{prefix}{start_num[:-len(right)]}{right}"
            else:
                rebuilt = f"{prefix}{right}"
            expanded.append(rebuilt)
        else:
            expanded.append(right)
    else:
        expanded.append(right)
    return expanded


def _expand_aa_variants(cleaned: str) -> list[str]:
    """Normalize Akademieausgabe variants: AA IV 421, IV:421, AA 4:421, IV, 421."""
    m = _AA_RE.match(cleaned)
    if not m:
        return []
    vol_raw = m.group(1).lower()
    page_start = m.group(2)
    page_end = m.group(3)

    if vol_raw in _ROMAN_TO_ARABIC:
        roman = vol_raw
        arabic = _ROMAN_TO_ARABIC[vol_raw]
    elif vol_raw.isdigit() and int(vol_raw) in _ARABIC_TO_ROMAN:
        arabic = int(vol_raw)
        roman = _ARABIC_TO_ROMAN[arabic]
    else:
        return []

    # Avoid misclassifying plain integer-comma or decimal section references like "7.2" without "aa"
    if not cleaned.lower().startswith("aa") and vol_raw.isdigit() and ":" not in cleaned:
        return []

    variants: list[str] = []
    for pg in (page_start, page_end):
        if not pg:
            continue
        variants.append(f"aa{arabic}:{pg}")
        variants.append(f"{roman}:{pg}")
        variants.append(f"aa{roman}{pg}")
    return variants


def _expand_single_part(part: str, out: list[str]) -> None:
    _append_unique(out, part)
    for rk in _expand_range_key(part):
        _append_unique(out, rk)
        mp_r = _PAGE_VAR_RE.match(rk)
        if mp_r:
            _append_unique(out, f"p.{mp_r.group(1)}")
            _append_unique(out, f"p{mp_r.group(1)}")
    mp = _PAGE_VAR_RE.match(part)
    if mp:
        _append_unique(out, f"p.{mp.group(1)}")
        _append_unique(out, f"p{mp.group(1)}")


def normalize_anchor(
    anchor: str,
    *,
    fallback_section_granularity: bool = False,
) -> tuple[str, list[str]]:
    """Normalize an academic anchor string and emit compatible lookup keys.

    Supports:
    - Stephanus / Bekker section fallback: "[327 A 1]" -> "327a1", "327a"
    - Kant A/B compound anchors: "A192/B237-238" -> "a192/b237-238", "a192", "b237-238", "b237", "b238"
    - Anchor ranges: "194b16–195b30" -> "194b16-195b30", "194b16", "195b30"
    - Akademieausgabe variants: "AA IV 421" / "IV:421" / "AA 4:421" -> "aa4:421", "iv:421", "aaiv421"
    - Page variants: "p. 1" / "p1" -> "p.1", "p1"
    """
    cleaned = _BRACKET_RE.sub("", anchor.strip())
    cleaned = _UNICODE_DASH_RE.sub("-", cleaned)
    norm = re.sub(r"\s+", "", cleaned).lower()
    keys: list[str] = []
    if norm:
        _append_unique(keys, norm)

        # 1. Kant A/B compound anchors separated by '/'
        if "/" in norm:
            for sub in norm.split("/"):
                sub = sub.strip()
                if sub:
                    _expand_single_part(sub, keys)
        else:
            _expand_single_part(norm, keys)

        # 2. Akademieausgabe (AA) variants
        for aa_key in _expand_aa_variants(cleaned):
            _append_unique(keys, aa_key)

    if fallback_section_granularity and keys:
        for existing in list(keys):
            m = _SECTION_FALLBACK_RE.match(existing)
            if m:
                _append_unique(keys, m.group(1))
    return norm, keys
