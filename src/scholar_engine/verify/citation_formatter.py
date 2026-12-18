"""Deterministic academic citation formatter (classical short-note, Chicago, GB/T 7714)."""

from __future__ import annotations


# (full_en, short_surname_en, zh_name)
_SCHOLAR_NAMES: dict[str, tuple[str, str, str]] = {
    "plato": ("Plato", "Plato", "柏拉图"),
    "aristotle": ("Aristotle", "Aristotle", "亚里士多德"),
    "kant": ("Immanuel Kant", "Kant", "康德"),
    "hume": ("David Hume", "Hume", "休谟"),
    "hegel": ("G. W. F. Hegel", "Hegel", "黑格尔"),
    "fichte": ("J. G. Fichte", "Fichte", "费希特"),
    "schelling": ("F. W. J. Schelling", "Schelling", "谢林"),
    "descartes": ("René Descartes", "Descartes", "笛卡尔"),
    "augustine": ("Augustine", "Augustine", "奥古斯丁"),
    "aquinas": ("Thomas Aquinas", "Aquinas", "托马斯·阿奎那"),
    "nietzsche": ("Friedrich Nietzsche", "Nietzsche", "尼采"),
    "marx": ("Karl Marx", "Marx", "马克思"),
    "confucius": ("Confucius", "Confucius", "孔子"),
    "mencius": ("Mencius", "Mencius", "孟子"),
    "zhuangzi": ("Zhuangzi", "Zhuangzi", "庄子"),
    "laozi": ("Laozi", "Laozi", "老子"),
    "mozi": ("Mozi", "Mozi", "墨子"),
    "zhuxi": ("Zhu Xi", "Zhu Xi", "朱熹"),
    "russell": ("Bertrand Russell", "Russell", "伯特兰·罗素"),
    "lewis": ("David Lewis", "Lewis", "大卫·刘易斯"),
    "woodward": ("James Woodward", "Woodward", "詹姆斯·伍德沃德"),
}

_SHORT_WORK_TITLES: dict[str, str] = {
    "kant:krv": "KrV",
    "kant:kpv": "KpV",
    "kant:ku": "KU",
    "kant:gms": "GMS",
    "kant:prolegomena": "Prol.",
    "aristotle:phys": "Phys.",
    "aristotle:physics": "Phys.",
    "aristotle:metaphysics": "Met.",
    "aristotle:met": "Met.",
    "aristotle:ne": "EN",
    "aristotle:en": "EN",
    "aristotle:pol": "Pol.",
    "aristotle:politics": "Pol.",
    "aristotle:de_anima": "De an.",
    "plato:euthyphro": "Euthyph.",
    "plato:republic": "Resp.",
    "plato:phaedo": "Phd.",
    "plato:meno": "Men.",
    "plato:symposium": "Symp.",
    "plato:apology": "Ap.",
    "plato:theaetetus": "Tht.",
    "plato:timaeus": "Ti.",
    "plato:parmenides": "Prm.",
    "hume:ehu": "EHU",
    "hume:treatise": "THN",
    "hume:thn": "THN",
    "hegel:phg": "PhG",
    "hegel:wl": "WL",
    "hegel:rph": "RPh",
    "descartes:meditations": "Med.",
    "descartes:discourse": "Disc.",
    "aquinas:st": "ST",
    "russell:cause1913": "On the Notion of Cause (1912–13)",
}


def _resolve_scholar_names(scholar_id: str) -> tuple[str, str, str]:
    key = (scholar_id or "").strip().lower()
    if key in _SCHOLAR_NAMES:
        return _SCHOLAR_NAMES[key]
    pretty = key.replace("_", " ").replace("-", " ").title() or "Unknown"
    return (pretty, pretty, pretty)


def format_citations(
    scholar_id: str,
    work_key: str,
    anchor: str,
    *,
    title_orig: str | None = None,
    title_zh: str | None = None,
    edition_id: str | None = None,
    citation_scheme: str | None = None,
    language: str | None = None,
) -> dict[str, str]:
    """Generate deterministic short-note, Chicago, and GB/T 7714 citation strings."""
    full_en, short_en, zh_name = _resolve_scholar_names(scholar_id)
    wk_norm = (work_key or "").strip().lower()
    anc = (anchor or "").strip()

    slug_part = work_key.split(":", 1)[-1] if ":" in work_key else work_key
    fallback_short_title = (title_orig or slug_part or work_key).strip()
    short_title = _SHORT_WORK_TITLES.get(wk_norm, fallback_short_title)

    is_classical_zh = (
        citation_scheme == "kanripo"
        or ((language or "").lower() in ("lzh", "zh") and wk_norm not in _SHORT_WORK_TITLES and bool(title_zh))
    )
    if is_classical_zh and title_zh:
        short_cite = f"《{title_zh.strip()}》{anc}".strip()
    else:
        short_cite = f"{short_en}, {short_title} {anc}".strip()

    chicago_title = (title_orig or title_zh or work_key).strip()
    ed_suffix = f" ({edition_id})" if edition_id else ""
    anchor_part = f", {anc}" if anc else ""
    is_journal = (citation_scheme or "").strip().lower() == "journal"
    if is_journal:
        chicago_cite = f'{full_en}, "{chicago_title}"{ed_suffix}{anchor_part}.'
    else:
        chicago_cite = f"{full_en}, {chicago_title}{ed_suffix}{anchor_part}."

    gbt_title = (title_zh or title_orig or work_key).strip()
    gbt_ed = f" ({edition_id})" if edition_id else ""
    gbt_anchor = f": {anc}" if anc else ""
    doc_type = "J" if is_journal else "M"
    gbt_cite = f"{zh_name}. {gbt_title}[{doc_type}].{gbt_ed}{gbt_anchor}."

    return {
        "short": short_cite,
        "chicago": chicago_cite,
        "gbt7714": gbt_cite,
    }
