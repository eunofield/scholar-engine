"""Built-in public-domain starter corpus presets for instant cold-start onboarding."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import yaml

from scholar_engine.config import resolve_scholar_dir
from scholar_engine.pipeline.ingest import ingest_scholar


PRESETS_DATA_DIR = Path(__file__).resolve().parents[1] / "presets_data"
_CUSTOM_ANCHOR_RE = r"【([^】]+)】"


def _scholar_specs() -> dict[str, dict[str, Any]]:
    """Declarative manifests & bundled public-domain files for built-in starter scholars."""
    return {
        "aristotle": {
            "files": [
                ("causality/aristotle_phys_grc.md", "aristotle_phys_grc.md"),
                ("causality/aristotle_phys_zh.md", "aristotle_phys_zh.md"),
            ],
            "manifest": {
                "schema_version": "2.3",
                "scholar_id": "aristotle",
                "display_name": {"zh": "亚里士多德", "orig": "Ἀριστοτέλης", "en": "Aristotle"},
                "primary_languages": ["grc"],
                "secondary_languages": ["zh"],
                "citation_scheme": "bekker",
                "citation_config": {"fallback_section_granularity": True},
                "term_glossary": [
                    {
                        "orig": "αἴτιον",
                        "variants": ["αἰτία", "αἴτια"],
                        "translit": "aition",
                        "en": ["cause", "explanation"],
                        "zh": ["原因", "四因", "因果", "根据"],
                    }
                ],
                "sources": [
                    {
                        "work_key": "aristotle:phys",
                        "title_orig": "Φυσικὴ ἀκρόασις (Physica)",
                        "title_zh": "物理学（Bekker 希腊原典）",
                        "edition_id": "bekker-grc",
                        "edition_tier": "critical_open",
                        "language": "grc",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/aristotle_phys_grc.md",
                        "default_note_layer": "apparatus",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                        "biblio": {
                            "title_orig": "Physica",
                            "title_zh": "物理学",
                            "editor": "Immanuel Bekker",
                            "place": "Berlin",
                            "publisher": "Reimer",
                            "year": "1831",
                        },
                    },
                    {
                        "work_key": "aristotle:phys",
                        "title_orig": "Physica",
                        "title_zh": "物理学（中译对照参考）",
                        "edition_id": "starter-zh",
                        "edition_tier": "public_domain_fallback",
                        "language": "zh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/aristotle_phys_zh.md",
                        "default_note_layer": "translator",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                    },
                ],
            },
        },
        "mozi": {
            "files": [
                ("causality/mozi_jing_lzh.md", "mozi_jing_lzh.md"),
                ("causality/mozi_jing_zh.md", "mozi_jing_zh.md"),
            ],
            "manifest": {
                "schema_version": "2.3",
                "scholar_id": "mozi",
                "display_name": {"zh": "墨子", "orig": "墨子", "en": "Mozi"},
                "primary_languages": ["lzh"],
                "secondary_languages": ["zh"],
                "citation_scheme": "kanripo",
                "citation_config": {"fallback_section_granularity": False},
                "term_glossary": [
                    {
                        "orig": "故",
                        "variants": ["小故", "大故"],
                        "translit": "gu",
                        "en": ["cause", "condition", "reason"],
                        "zh": ["故", "原因", "条件"],
                    }
                ],
                "sources": [
                    {
                        "work_key": "mozi:jing",
                        "title_orig": "墨子·經上 / 經說上",
                        "title_zh": "墨子·经上",
                        "edition_id": "krp-lzh",
                        "edition_tier": "critical_open",
                        "language": "lzh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/mozi_jing_lzh.md",
                        "default_note_layer": "apparatus",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                        "biblio": {
                            "title_orig": "墨子·經上",
                            "title_zh": "墨子·经上",
                            "editor": "孙诒让《墨子间诂》校",
                        },
                    },
                    {
                        "work_key": "mozi:jing",
                        "title_orig": "墨子·經上 / 經說上",
                        "title_zh": "墨子·经上（白话释读参考）",
                        "edition_id": "starter-zh",
                        "edition_tier": "public_domain_fallback",
                        "language": "zh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/mozi_jing_zh.md",
                        "default_note_layer": "translator",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                    },
                ],
            },
        },
        "hume": {
            "files": [
                ("causality/hume_ehu_en.md", "hume_ehu_en.md"),
                ("causality/hume_ehu_zh.md", "hume_ehu_zh.md"),
            ],
            "manifest": {
                "schema_version": "2.3",
                "scholar_id": "hume",
                "display_name": {"zh": "休谟", "orig": "David Hume", "en": "David Hume"},
                "primary_languages": ["en"],
                "secondary_languages": ["zh"],
                "citation_scheme": "section",
                "citation_config": {"fallback_section_granularity": False},
                "term_glossary": [
                    {
                        "orig": "Cause",
                        "variants": ["constant conjunction", "conjoined"],
                        "translit": "",
                        "en": ["cause", "causation", "effect"],
                        "zh": ["原因", "因果", "恒常联结"],
                    }
                ],
                "sources": [
                    {
                        "work_key": "hume:ehu",
                        "title_orig": "An Enquiry concerning Human Understanding",
                        "title_zh": "人类理智研究（1777 年公版英文原典）",
                        "edition_id": "1777-en",
                        "edition_tier": "critical_open",
                        "language": "en",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/hume_ehu_en.md",
                        "default_note_layer": "editorial",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                        "biblio": {
                            "title_orig": "An Enquiry concerning Human Understanding",
                            "title_zh": "人类理智研究",
                            "place": "London",
                            "publisher": "T. Cadell",
                            "year": "1777",
                        },
                    },
                    {
                        "work_key": "hume:ehu",
                        "title_orig": "An Enquiry concerning Human Understanding",
                        "title_zh": "人类理智研究（中译对照参考）",
                        "edition_id": "starter-zh",
                        "edition_tier": "public_domain_fallback",
                        "language": "zh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/hume_ehu_zh.md",
                        "default_note_layer": "translator",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                    },
                ],
            },
        },
        "kant": {
            "files": [
                ("causality/kant_krv_de.md", "kant_krv_de.md"),
                ("causality/kant_krv_zh.md", "kant_krv_zh.md"),
            ],
            "manifest": {
                "schema_version": "2.3",
                "scholar_id": "kant",
                "display_name": {"zh": "康德", "orig": "Immanuel Kant", "en": "Immanuel Kant"},
                "primary_languages": ["de"],
                "secondary_languages": ["zh"],
                "citation_scheme": "aa",
                "citation_config": {"fallback_section_granularity": True},
                "term_glossary": [
                    {
                        "orig": "Kausalität",
                        "variants": ["Ursache", "Wirkung", "Veränderung"],
                        "translit": "",
                        "en": ["causality", "cause", "effect"],
                        "zh": ["因果", "因果律", "原因", "变化"],
                    }
                ],
                "sources": [
                    {
                        "work_key": "kant:krv",
                        "title_orig": "Kritik der reinen Vernunft",
                        "title_zh": "纯粹理性批判（1787 年 B 版德文原典）",
                        "edition_id": "1787-de",
                        "edition_tier": "critical_open",
                        "language": "de",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/kant_krv_de.md",
                        "default_note_layer": "apparatus",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                        "biblio": {
                            "title_orig": "Kritik der reinen Vernunft",
                            "title_zh": "纯粹理性批判",
                            "place": "Riga",
                            "publisher": "Johann Friedrich Hartknoch",
                            "year": "1787",
                        },
                    },
                    {
                        "work_key": "kant:krv",
                        "title_orig": "Kritik der reinen Vernunft",
                        "title_zh": "纯粹理性批判（中译对照参考）",
                        "edition_id": "starter-zh",
                        "edition_tier": "public_domain_fallback",
                        "language": "zh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/kant_krv_zh.md",
                        "default_note_layer": "translator",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                    },
                ],
            },
        },
        "russell": {
            "files": [
                ("causality/russell_cause1913_en.md", "russell_cause1913_en.md"),
                ("causality/russell_cause1913_zh.md", "russell_cause1913_zh.md"),
            ],
            "manifest": {
                "schema_version": "2.3",
                "scholar_id": "russell",
                "display_name": {"zh": "罗素", "orig": "Bertrand Russell", "en": "Bertrand Russell"},
                "primary_languages": ["en"],
                "secondary_languages": ["zh"],
                "citation_scheme": "journal",
                "citation_config": {"fallback_section_granularity": False},
                "term_glossary": [
                    {
                        "orig": "causation",
                        "variants": ["law of causality", "cause"],
                        "translit": "",
                        "en": ["causation", "causality"],
                        "zh": ["因果", "因果律", "原因"],
                    }
                ],
                "sources": [
                    {
                        "work_key": "russell:cause1913",
                        "title_orig": "On the Notion of Cause",
                        "title_zh": "论原因概念（PAS 13, 1912–13）",
                        "edition_id": "pas-13",
                        "edition_tier": "critical_open",
                        "language": "en",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/russell_cause1913_en.md",
                        "default_note_layer": "apparatus",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                        "biblio": {
                            "title_orig": "On the Notion of Cause",
                            "title_zh": "论原因概念",
                            "journal": "Proceedings of the Aristotelian Society",
                            "volume": "13",
                            "year": "1912–13",
                            "pages": "1–26",
                        },
                    },
                    {
                        "work_key": "russell:cause1913",
                        "title_orig": "On the Notion of Cause",
                        "title_zh": "论原因概念（中译对照参考）",
                        "edition_id": "starter-zh",
                        "edition_tier": "public_domain_fallback",
                        "language": "zh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/russell_cause1913_zh.md",
                        "default_note_layer": "translator",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                    },
                ],
            },
        },
        "plato": {
            "files": [
                ("plato/euthyphro_grc.xml", "euthyphro_grc.xml"),
                ("plato/euthyphro_zh.md", "euthyphro_zh.md"),
            ],
            "manifest": {
                "schema_version": "2.3",
                "scholar_id": "plato",
                "display_name": {"zh": "柏拉图", "orig": "Πλάτων", "en": "Plato"},
                "primary_languages": ["grc"],
                "secondary_languages": ["zh"],
                "citation_scheme": "stephanus",
                "citation_config": {"fallback_section_granularity": True},
                "term_glossary": [
                    {
                        "orig": "ὅσιον",
                        "variants": ["ὁσίου", "ἀνόσιον", "ἀνοσιότητα"],
                        "translit": "hosion",
                        "en": ["piety", "holiness"],
                        "zh": ["虔敬", "敬虔", "虔诚"],
                    }
                ],
                "sources": [
                    {
                        "work_key": "plato:euthyphro",
                        "title_orig": "Εὐθύφρων",
                        "title_zh": "游叙弗伦篇",
                        "edition_id": "burnet-grc",
                        "edition_tier": "critical_open",
                        "language": "grc",
                        "adapter": "tei_xml",
                        "local_path": "raw_drop/euthyphro_grc.xml",
                        "default_note_layer": "apparatus",
                        "work_category": "core_treatise",
                    },
                    {
                        "work_key": "plato:euthyphro",
                        "title_orig": "Εὐθύφρων",
                        "title_zh": "游叙弗伦篇（中译对照参考）",
                        "edition_id": "starter-zh",
                        "edition_tier": "public_domain_fallback",
                        "language": "zh",
                        "adapter": "markdown_raw",
                        "local_path": "raw_drop/euthyphro_zh.md",
                        "default_note_layer": "translator",
                        "margin_anchor_regex": _CUSTOM_ANCHOR_RE,
                        "work_category": "core_treatise",
                    },
                ],
            },
        },
    }


PRESET_CATALOG: dict[str, dict[str, Any]] = {
    "causality-starter": {
        "name": "Causality Starter (5 Public-Domain Thinkers)",
        "scholars": ["aristotle", "mozi", "hume", "kant", "russell"],
        "description_zh": "内置五位公版思想家（亚里士多德、墨子、休谟、康德、罗素）因果论核心段落与术语表，开箱即可验证演示台账 vault/topics/what-is-causality/ledger.md。",
        "description_en": "Bundled public-domain primary-source excerpts for Aristotle, Mozi, Hume, Kant, and Russell with glossaries matching the causality sample ledger.",
    },
    "plato-euthyphro-starter": {
        "name": "Plato Euthyphro Starter (Greek TEI-XML + Chinese)",
        "scholars": ["plato"],
        "description_zh": "柏拉图《游叙弗伦篇》希腊语 TEI-XML（2a–10a）与中译平行对照样例，含校勘异文与译者注分层。",
        "description_en": "Plato's Euthyphro (2a–10a) Greek TEI-XML with parallel Chinese reference and separated apparatus/translator notes.",
    },
    "kant-krv-second-analogy": {
        "name": "Kant KrV Second Analogy (A189/B232–A192/B237-238)",
        "scholars": ["kant"],
        "description_zh": "康德《纯粹理性批判》第二类比德中双版对照，演示 A/B 复合页码检索与归一化。",
        "description_en": "Kant's Critique of Pure Reason Second Analogy in German and Chinese demonstrating compound A/B anchor normalization.",
    },
}


def list_presets() -> list[dict[str, Any]]:
    """Return metadata for all built-in public-domain starter presets."""
    return [
        {
            "id": pid,
            "name": meta["name"],
            "scholars": list(meta["scholars"]),
            "description_zh": meta["description_zh"],
            "description_en": meta["description_en"],
            "offline_ready": True,
        }
        for pid, meta in PRESET_CATALOG.items()
    ]


def install_preset(
    preset_id: str,
    *,
    base_dir: Path | None = None,
    force: bool = False,
    ingest: bool = True,
) -> dict[str, Any]:
    """Install a built-in public-domain starter preset using relative paths only."""
    if preset_id not in PRESET_CATALOG:
        available = ", ".join(sorted(PRESET_CATALOG))
        raise ValueError(f"Unknown preset '{preset_id}'. Available presets: {available}")

    root = Path(base_dir) if base_dir is not None else Path.cwd()
    specs = _scholar_specs()
    preset = PRESET_CATALOG[preset_id]
    installed: list[str] = []
    ingest_results: list[dict[str, Any]] = []

    for sid in preset["scholars"]:
        spec = specs[sid]
        scholar_dir = resolve_scholar_dir(sid, root)
        raw_drop = scholar_dir / "raw_drop"
        for sub in ("raw_drop", "parsed", "toc"):
            (scholar_dir / sub).mkdir(parents=True, exist_ok=True)

        for rel_src, dst_name in spec["files"]:
            src_file = PRESETS_DATA_DIR / rel_src
            if not src_file.exists():
                raise FileNotFoundError(f"Preset asset missing: {src_file}")
            dst_file = raw_drop / dst_name
            if not dst_file.exists() or force:
                shutil.copyfile(src_file, dst_file)

        manifest_path = scholar_dir / "manifest.yaml"
        if not manifest_path.exists() or force:
            manifest_path.write_text(
                yaml.safe_dump(spec["manifest"], allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
        installed.append(sid)

        if ingest:
            ingest_results.append(ingest_scholar(sid, base_dir=root))

    return {
        "preset_id": preset_id,
        "name": preset["name"],
        "scholars_installed": installed,
        "ingested": ingest,
        "ingest_results": ingest_results,
    }
