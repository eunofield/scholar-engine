"""Deterministic academic citation formatter (inline short, Chinese humanities, Chicago, GB/T 7714, BibTeX)."""

from __future__ import annotations

import re
from typing import Any


# (full_en, short_surname_en, zh_name, default_nationality_zh)
_SCHOLAR_NAMES: dict[str, tuple[str, str, str, str]] = {
    "plato": ("Plato", "Plato", "柏拉图", "古希腊"),
    "aristotle": ("Aristotle", "Aristotle", "亚里士多德", "古希腊"),
    "kant": ("Immanuel Kant", "Kant", "康德", "德"),
    "hume": ("David Hume", "Hume", "休谟", "英"),
    "hegel": ("G. W. F. Hegel", "Hegel", "黑格尔", "德"),
    "fichte": ("J. G. Fichte", "Fichte", "费希特", "德"),
    "schelling": ("F. W. J. Schelling", "Schelling", "谢林", "德"),
    "descartes": ("René Descartes", "Descartes", "笛卡尔", "法"),
    "augustine": ("Augustine", "Augustine", "奥古斯丁", "古罗马"),
    "aquinas": ("Thomas Aquinas", "Aquinas", "托马斯·阿奎那", "意"),
    "nietzsche": ("Friedrich Nietzsche", "Nietzsche", "尼采", "德"),
    "marx": ("Karl Marx", "Marx", "马克思", "德"),
    "confucius": ("Confucius", "Confucius", "孔子", ""),
    "mencius": ("Mencius", "Mencius", "孟子", ""),
    "zhuangzi": ("Zhuangzi", "Zhuangzi", "庄子", ""),
    "laozi": ("Laozi", "Laozi", "老子", ""),
    "mozi": ("Mozi", "Mozi", "墨子", ""),
    "zhuxi": ("Zhu Xi", "Zhu Xi", "朱熹", ""),
    "russell": ("Bertrand Russell", "Russell", "伯特兰·罗素", "英"),
    "lewis": ("David Lewis", "Lewis", "大卫·刘易斯", "美"),
    "woodward": ("James Woodward", "Woodward", "詹姆斯·伍德沃德", "美"),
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
    "russell:cause1913": "On the Notion of Cause",
}

_PAGE_PREFIX_RE = re.compile(r"^pp?\.\s*", re.I)


def _resolve_scholar_names(scholar_id: str) -> tuple[str, str, str, str]:
    key = (scholar_id or "").strip().lower()
    if key in _SCHOLAR_NAMES:
        return _SCHOLAR_NAMES[key]
    pretty = key.replace("_", " ").replace("-", " ").title() or "Unknown"
    return (pretty, pretty, pretty, "")


def _clean_bib(biblio: dict[str, Any] | None) -> dict[str, str]:
    if not biblio:
        return {}
    return {
        str(k): str(v).strip()
        for k, v in biblio.items()
        if v is not None and str(v).strip()
    }


def _strip_page_prefix(anchor: str) -> str:
    return _PAGE_PREFIX_RE.sub("", anchor).strip() or anchor


def _bibtex_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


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
    biblio: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Generate 5 deterministic citation formats without leaking internal edition IDs."""
    del edition_id  # Intentionally unused in formal scholarly citations
    bib = _clean_bib(biblio)

    base_full_en, base_short_en, base_zh_name, base_nat_zh = _resolve_scholar_names(scholar_id)
    full_en = bib.get("author_en") or base_full_en
    short_en = (bib.get("author_en", "").split()[-1] if bib.get("author_en") else "") or base_short_en
    zh_name = bib.get("author_zh") or base_zh_name
    nat_zh = bib["nationality_zh"] if "nationality_zh" in bib else base_nat_zh

    wk_norm = (work_key or "").strip().lower()
    anc = (anchor or "").strip()
    slug_part = work_key.split(":", 1)[-1] if ":" in work_key else work_key
    is_journal = (citation_scheme or "").strip().lower() == "journal"

    eff_title_orig = (bib.get("title_orig") or title_orig or "").strip()
    eff_title_zh = (bib.get("title_zh") or title_zh or "").strip()

    fallback_short_title = eff_title_orig or slug_part or work_key
    short_title = _SHORT_WORK_TITLES.get(wk_norm, fallback_short_title)

    is_classical_zh = (
        citation_scheme == "kanripo"
        or ((language or "").lower() in ("lzh", "zh") and wk_norm not in _SHORT_WORK_TITLES and bool(eff_title_zh))
    )

    year = bib.get("year", "")
    journal = bib.get("journal", "")
    volume = bib.get("volume", "")
    issue = bib.get("issue", "")
    pages = bib.get("pages", "")
    translator = bib.get("translator", "")
    editor = bib.get("editor", "")
    publisher = bib.get("publisher", "")
    place = bib.get("place", "")
    doi = bib.get("doi", "")

    # 1. Adaptive inline short note
    if is_classical_zh and eff_title_zh:
        short_cite = f"《{eff_title_zh}》{anc}".strip()
    elif is_journal:
        if year:
            short_cite = f"{short_en} {year}" + (f", {anc}" if anc else "")
        else:
            short_cite = f"{short_en}, {short_title}" + (f" {anc}" if anc else "")
    else:
        short_cite = f"{short_en}, {short_title} {anc}".strip()

    # 2. Chinese humanities footnote style (中文人文脚注体)
    zh_author_prefix = f"[{nat_zh}] {zh_name}" if nat_zh else zh_name
    zh_title = eff_title_zh or eff_title_orig or work_key
    if is_journal:
        parts_zh = [f"{zh_author_prefix}：《{zh_title}》"]
        if journal:
            j_info = f"载《{journal}》"
            if year:
                j_info += f"{year}年"
            if volume:
                j_info += f"第{volume}卷"
            if issue:
                j_info += f"第{issue}期"
            parts_zh.append(j_info)
        elif year:
            parts_zh.append(f"（{year}）")
        if anc:
            parts_zh.append(anc)
        zh_humanities = "，".join(parts_zh) + "。"
    else:
        parts_zh = [f"{zh_author_prefix}：《{zh_title}》"]
        if translator:
            parts_zh.append(f"{translator}译")
        if editor:
            parts_zh.append(f"{editor}编")
        pub_seg = ""
        if place and publisher and year:
            pub_seg = f"{place}：{publisher}，{year}年"
        elif place and publisher:
            pub_seg = f"{place}：{publisher}"
        elif publisher and year:
            pub_seg = f"{publisher}，{year}年"
        elif place and year:
            pub_seg = f"{place}，{year}年"
        elif publisher:
            pub_seg = publisher
        elif year:
            parts_zh[0] = f"{parts_zh[0]}（{year}）"
        if pub_seg:
            parts_zh.append(pub_seg)
        if anc:
            parts_zh.append(anc)
        zh_humanities = "，".join(parts_zh) + "。"

    # 3. Chicago Notes & Bibliography
    chi_title = eff_title_orig or eff_title_zh or work_key
    if is_journal:
        chi_anchor = _strip_page_prefix(anc) if anc else ""
        chi_head = f'{full_en}, "{chi_title},"'
        j_meta = ""
        if journal:
            j_meta += f" {journal}"
        if volume:
            j_meta += f" {volume}"
        if issue:
            j_meta += f", no. {issue}"
        if year:
            j_meta += f" ({year})"
        chicago_cite = f"{chi_head}{j_meta}" + (f": {chi_anchor}" if chi_anchor else "") + "."
    else:
        chi_parts = [f"{full_en}, {chi_title}"]
        if editor:
            chi_parts.append(f"ed. {editor}")
        if translator:
            chi_parts.append(f"trans. {translator}")
        chi_body = ", ".join(chi_parts)
        pub_bits: list[str] = []
        if place and publisher:
            pub_bits.append(f"{place}: {publisher}")
        elif publisher:
            pub_bits.append(publisher)
        elif place:
            pub_bits.append(place)
        if year:
            pub_bits.append(year)
        if pub_bits:
            chi_body += f" ({', '.join(pub_bits)})"
        if anc:
            chi_body += f", {anc}"
        chicago_cite = chi_body + "."

    # 4. GB/T 7714-2015
    gbt_title = eff_title_zh or eff_title_orig or work_key
    if is_journal:
        gbt_anchor = _strip_page_prefix(anc) if anc else ""
        gbt_head = f"{zh_name}. {gbt_title}[J]"
        j_bits: list[str] = []
        if journal:
            j_bits.append(journal)
        if year:
            j_bits.append(year)
        if volume:
            vol_str = f"{volume}({issue})" if issue else volume
            j_bits.append(vol_str)
        elif issue:
            j_bits.append(f"({issue})")
        j_str = f". {', '.join(j_bits)}" if j_bits else ""
        gbt_cite = f"{gbt_head}{j_str}" + (f": {gbt_anchor}" if gbt_anchor else "") + "."
    else:
        gbt_head = f"{zh_name}. {gbt_title}[M]"
        m_pub = ""
        if place and publisher and year:
            m_pub = f". {place}: {publisher}, {year}"
        elif publisher and year:
            m_pub = f". {publisher}, {year}"
        elif place and year:
            m_pub = f". {place}, {year}"
        elif publisher:
            m_pub = f". {publisher}"
        elif year:
            m_pub = f". {year}"
        gbt_cite = f"{gbt_head}{m_pub}" + (f": {anc}" if anc else "") + "."

    # 5. BibTeX (for Zotero / LaTeX / Pandoc)
    key_scholar = re.sub(r"[^a-zA-Z0-9]+", "", (scholar_id or "scholar").lower()) or "scholar"
    key_year = re.sub(r"[^0-9]+", "", year)[:4]
    key_work = re.sub(r"[^a-zA-Z0-9]+", "", slug_part.lower()) or "work"
    bib_key = f"{key_scholar}{key_year}_{key_work}"
    entry_type = "article" if is_journal else "book"
    bib_title = eff_title_orig or eff_title_zh or work_key
    bib_fields: list[tuple[str, str]] = [
        ("author", full_en),
        ("title", bib_title),
    ]
    if is_journal and journal:
        bib_fields.append(("journal", journal))
    if editor:
        bib_fields.append(("editor", editor))
    if translator:
        bib_fields.append(("translator", translator))
    if volume:
        bib_fields.append(("volume", volume))
    if issue:
        bib_fields.append(("number", issue))
    if publisher:
        bib_fields.append(("publisher", publisher))
    if place:
        bib_fields.append(("address", place))
    if year:
        bib_fields.append(("year", year))
    if pages:
        bib_fields.append(("pages", pages))
    if doi:
        bib_fields.append(("doi", doi))
    if anc:
        bib_fields.append(("note", f"Anchor: {anc}"))

    field_lines = ",\n".join(f"  {k} = {{{_bibtex_escape(v)}}}" for k, v in bib_fields)
    bibtex_cite = f"@{entry_type}{{{bib_key},\n{field_lines}\n}}"

    return {
        "short": short_cite,
        "zh_humanities": zh_humanities,
        "chicago": chicago_cite,
        "gbt7714": gbt_cite,
        "bibtex": bibtex_cite,
    }
