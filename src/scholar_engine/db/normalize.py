"""Multilingual text normalization and citation anchor normalization."""

from __future__ import annotations

import re
import unicodedata
from typing import Mapping


_PUNCT_RE = re.compile(r"[^\w\s\u4e00-\u9fff]+", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
_BRACKET_RE = re.compile(r"^[\[\]【】()（）\s]+|[\[\]【】()（）\s]+$")
_SECTION_FALLBACK_RE = re.compile(r"^(\d{1,4}[a-e])\d{1,2}$")


def strip_diacritics(text: str) -> str:
    """Decompose Unicode via NFD and strip all combining marks (Mn)."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _try_opencc(text: str, profile: str = "t2s") -> str:
    try:
        from opencc import OpenCC  # type: ignore[import-not-found]

        return OpenCC(profile).convert(text)
    except Exception:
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
    - zh / lzh: optional OpenCC conversion + CJK unigram/bigram expansion for FTS5.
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


def normalize_anchor(
    anchor: str,
    *,
    fallback_section_granularity: bool = False,
) -> tuple[str, list[str]]:
    """Normalize an academic anchor string and optionally emit section-level fallback keys.

    Example:
        "[327 A 1]" -> ("327a1", ["327a1", "327a"]) when fallback_section_granularity=True
    """
    cleaned = _BRACKET_RE.sub("", anchor.strip())
    norm = re.sub(r"\s+", "", cleaned).lower()
    keys = [norm] if norm else []

    if fallback_section_granularity and norm:
        m = _SECTION_FALLBACK_RE.match(norm)
        if m:
            section_key = m.group(1)
            if section_key not in keys:
                keys.append(section_key)
    return norm, keys
