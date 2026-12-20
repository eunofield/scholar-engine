"""Reproducible builder for the offline interactive causality ledger demo (`docs/demo.html`)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from scholar_engine.vault.render_html import render_markdown_to_html


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = ROOT / "vault" / "topics" / "what-is-causality" / "ledger.md"
DEFAULT_OUT = ROOT / "docs" / "demo.html"

EXTRA_SOURCES: dict[str, Any] = {
    "aristotle:phys#194b23": {
        "scholar_id": "aristotle",
        "work_key": "aristotle:phys",
        "anchor": "194b23",
        "editions": [
            {
                "edition_id": "bekker-grc",
                "edition_tier": "critical_open",
                "language": "grc",
                "citation_scheme": "bekker",
                "title_orig": "Φυσικὴ ἀκρόασις (Physica)",
                "title_zh": "物理学（Bekker 希腊原典）",
                "matched_anchor": "194b23",
                "biblio": {
                    "title_orig": "Physica",
                    "title_zh": "物理学",
                    "editor": "Immanuel Bekker",
                    "place": "Berlin",
                    "publisher": "Reimer",
                    "year": "1831",
                },
                "passages": [
                    {
                        "canonical_anchor": "194b17",
                        "text_raw": "ἐπεὶ δὲ τὸ εἰδέναι καὶ τὸ ἐπίστασθαι συμβαίνει περὶ πάσας τὰς μεθόδους, ὧν εἰσὶν ἀρχαὶ ἢ αἴτια ἢ στοιχεῖα, ἐκ τοῦ ταῦτα γνωρίζειν...",
                        "is_match": False,
                    },
                    {
                        "canonical_anchor": "194b23",
                        "text_raw": "ἕνα μὲν οὖν τρόπον αἴτιον λέγεται τὸ ἐξ οὗ γίγνεταί τι ἐνυπάρχοντος, οἷον ὁ χαλκὸς τοῦ ἀνδριάντος καὶ ὁ ἄργυρος τῆς φιάλης καὶ τὰ τούτων γένη.",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "194b26",
                        "text_raw": "ἄλλον δὲ τὸ εἶδος καὶ τὸ παράδειγμα, τοῦτο δ’ ἐστὶν ὁ λόγος ὁ τοῦ τί ἦν εἶναι καὶ τὰ τούτων γένη...",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "app. 194b23",
                            "canonical_anchor": "194b23",
                            "text_raw": "Bekker 1831 版：ἐνυπάρχοντος（内在于生成物之中）为四因首义“质料因”之关键界定，对应《形而上学》Δ.2 1013a24 平行文本。",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "194b23",
                            "text_raw": "公版底本依据 Perseus / Bekker 标准页码分节对齐。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "bekker",
                "title_orig": "Physica",
                "title_zh": "物理学（中译对照参考）",
                "matched_anchor": "194b23",
                "passages": [
                    {
                        "canonical_anchor": "194b23",
                        "text_raw": "在一种意义上，“原因”指事物由之生成并内在于其中的东西，例如青铜是雕像的原因，白银是圣杯的原因，以及它们各自的属。",
                        "is_match": True,
                    }
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "194b23",
                            "text_raw": "αἴτιον 兼含现代汉语“原因”与“解释性根源/理由”；此处为示例直译，研究引用应核对希腊原词及权威中译本。",
                        }
                    ],
                },
            },
        ],
    },
    "aristotle:phys#194b29": {
        "scholar_id": "aristotle",
        "work_key": "aristotle:phys",
        "anchor": "194b29",
        "editions": [
            {
                "edition_id": "bekker-grc",
                "edition_tier": "critical_open",
                "language": "grc",
                "citation_scheme": "bekker",
                "title_orig": "Φυσικὴ ἀκρόασις (Physica)",
                "title_zh": "物理学（Bekker 希腊原典）",
                "matched_anchor": "194b29",
                "biblio": {
                    "title_orig": "Physica",
                    "title_zh": "物理学",
                    "editor": "Immanuel Bekker",
                    "place": "Berlin",
                    "publisher": "Reimer",
                    "year": "1831",
                },
                "passages": [
                    {
                        "canonical_anchor": "194b29",
                        "text_raw": "ἔτι ὅθεν ἡ ἀρχὴ τῆς μεταβολῆς ἡ πρώτη ἢ τῆς ἠρεμήσεως, οἷον ὁ βουλεύσας αἴτιος, καὶ ὁ πατὴρ τοῦ τέκνου, καὶ ὅλως τὸ ποιοῦν τοῦ ποιουμένου καὶ τὸ μεταβάλλον τοῦ μεταβαλλομένου.",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "194b32",
                        "text_raw": "ἔτι ὡς τὸ τέλος· τοῦτο δ’ ἐστὶν τὸ οὗ ἕνεκα, οἷον τοῦ περιπατεῖν ἡ ὑγίεια.",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "app. 194b29",
                            "canonical_anchor": "194b29",
                            "text_raw": "Bekker 1831 / Ross 校勘本：ἡ πρώτη（第一/首要开端）标明了严格意义上的动力因起点，后世拉丁经院哲学译为 causa efficiens。",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "194b29",
                            "text_raw": "194b29 界定动力因（“变化或静止的第一开端”），紧接的 194b32 界定目的因（“为了什么”，如散步是为了健康）。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "bekker",
                "title_orig": "Physica",
                "title_zh": "物理学（中译对照参考）",
                "matched_anchor": "194b29",
                "passages": [
                    {
                        "canonical_anchor": "194b29",
                        "text_raw": "再者，变化或静止的第一开端也是原因，例如出谋划策者是原因，父亲是孩子的原因，总之主动者是受动者的原因，引起变化者是被变化者的原因。",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "194b32",
                        "text_raw": "再者，作为目的的东西也是原因，即“为了什么”（之所以然之目的），例如健康是散步的原因。",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "194b29",
                            "text_raw": "注意 ὁ βουλεύσας（深思熟虑/谋划者）与 ὁ πατήρ（父亲）并举，表明亚里士多德的动力因既包含意向行动者也包含自然生成起点。",
                        }
                    ],
                },
            },
        ],
    },
    "mozi:jing#A1": {
        "scholar_id": "mozi",
        "work_key": "mozi:jing",
        "anchor": "A1",
        "editions": [
            {
                "edition_id": "krp-lzh",
                "edition_tier": "critical_open",
                "language": "lzh",
                "citation_scheme": "kanripo",
                "title_orig": "墨子·經上 / 經說上",
                "title_zh": "墨子·经上",
                "matched_anchor": "A1",
                "biblio": {
                    "title_orig": "墨子·經上",
                    "title_zh": "墨子·经上",
                    "editor": "孙诒让《墨子间诂》校",
                },
                "passages": [
                    {
                        "canonical_anchor": "经上 A1",
                        "text_raw": "故，所得而后成也。",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "经说上 A1",
                        "text_raw": "故：小故，有之不必然，无之必不然。体也，若有端。大故，有之必然，无之必不然。若见之成见也。",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "间诂校记",
                            "canonical_anchor": "A1",
                            "text_raw": "传世道藏本《经说上》“大故”作“有之必無然，若見之成見也”；清末孙诒让《墨子间诂》据文意与对偶例校改“无然”为“然”，近世谭戒甫、高亨等亦多从“有之必然，无之必不然”之校读。",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "A1",
                            "text_raw": "依汉籍公版底本与现代整理本“A1（经上第一条）”通行编号对齐，兼采《经上》界说与《经说上》疏解。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "kanripo",
                "title_orig": "墨子·經上 / 經說上",
                "title_zh": "墨子·经上（白话释读参考）",
                "matched_anchor": "A1",
                "passages": [
                    {
                        "canonical_anchor": "经上 A1",
                        "text_raw": "“故”（原因/根据），是指必须具备它之后事物才得以成就的条件。",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "经说上 A1",
                        "text_raw": "“故”分为两类：小故（必要条件），有它未必就会产生结果，没有它则必然不会产生结果，如同整体中的一个部分（如几何之端点）；大故（充分必要条件），有它则结果必然产生，没有它则结果必然不产生，就像视觉诸条件齐备而必定成就视觉一样。",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "A1",
                            "text_raw": "“体也，若有端”呼应《经上》A2“体，分于兼也”，说明“小故”是作为整体必要构成要素的单一条件；学界常将此条与现代 Mackie 的 INUS 条件对照研究。",
                        }
                    ],
                },
            },
        ],
    },
    "hume:ehu#7.2": {
        "scholar_id": "hume",
        "work_key": "hume:ehu",
        "anchor": "7.2",
        "editions": [
            {
                "edition_id": "1777-en",
                "edition_tier": "critical_open",
                "language": "en",
                "citation_scheme": "section",
                "title_orig": "An Enquiry concerning Human Understanding",
                "title_zh": "人类理智研究（1777 年公版英文原典）",
                "matched_anchor": "7.2",
                "biblio": {
                    "title_orig": "An Enquiry concerning Human Understanding",
                    "title_zh": "人类理智研究",
                    "place": "London",
                    "publisher": "T. Cadell",
                    "year": "1777",
                },
                "passages": [
                    {
                        "canonical_anchor": "7.2 (§59)",
                        "text_raw": "When one particular species of event has always, in all instances, been conjoined with another, we make no longer any scruple of foretelling one upon the appearance of the other... We then call the one object, Cause; the other, Effect.",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "7.2 (§60)",
                        "text_raw": "We may define a cause to be an object, followed by another, and where all the objects similar to the first are followed by objects similar to the second. Or in other words where, if the first object had not been, the second never had existed.",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "1777 ed.",
                            "canonical_anchor": "7.2",
                            "text_raw": "1777 年伦敦死后定本（Selby-Bigge 版页码 74–76；Beauchamp 版 7.28–7.29）两处定义并列于同一段落内。",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "7.2",
                            "text_raw": "休谟在 §60 将“规则性定义”（constant conjunction）与“反事实定义”（if the first object had not been...）以“Or in other words”并置，现代分析哲学指出两者在逻辑与反例承受力上并不等价。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "section",
                "title_orig": "An Enquiry concerning Human Understanding",
                "title_zh": "人类理智研究（中译对照参考）",
                "matched_anchor": "7.2",
                "passages": [
                    {
                        "canonical_anchor": "7.2 (§59)",
                        "text_raw": "当某一特定种类的事件总是在所有事例中都与另一种事件相联结时，我们就不再犹豫，在其中一个出现时预言另一个……此时我们称前一对象为“原因”，称另一对象为“结果”。",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "7.2 (§60)",
                        "text_raw": "我们可以把原因定义为：一个对象继之以另一个对象，且凡与第一个相似的对象都继之以与第二个相似的对象；或者换言之，若没有第一个对象，第二个对象就绝不会存在。",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "7.2",
                            "text_raw": "conjoined（联结/伴随）在休谟文本中严格区分于“必然联系（necessary connexion）”；§60 后半句即大卫·刘易斯 1973 年反事实因果理论直接引为发端的一句。",
                        }
                    ],
                },
            },
        ],
    },
    "kant:krv#B232": {
        "scholar_id": "kant",
        "work_key": "kant:krv",
        "anchor": "B232",
        "editions": [
            {
                "edition_id": "1787-de",
                "edition_tier": "critical_open",
                "language": "de",
                "citation_scheme": "aa",
                "title_orig": "Kritik der reinen Vernunft",
                "title_zh": "纯粹理性批判（1787 年 B 版德文原典）",
                "matched_anchor": "B232",
                "biblio": {
                    "title_orig": "Kritik der reinen Vernunft",
                    "title_zh": "纯粹理性批判",
                    "place": "Riga",
                    "publisher": "Johann Friedrich Hartknoch",
                    "year": "1787",
                },
                "passages": [
                    {
                        "canonical_anchor": "B232",
                        "text_raw": "Grundsatz der Zeitfolge nach dem Gesetze der Kausalität. Alle Veränderungen geschehen nach dem Gesetze der Verknüpfung der Ursache und Wirkung.",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "B233",
                        "text_raw": "Ich nehme wahr, daß Erscheinungen auf einander folgen, d.i. daß ein Zustand der Dinge zu einer Zeit ist, dessen Gegenteil im vorigen Zustande war.",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "A189 异文",
                            "canonical_anchor": "B232",
                            "text_raw": "1781 年 A 版（A189）第二类比原命题为：“Alles, was geschieht (anhebt zu sein), setzt etwas voraus, worauf es nach einer Regel folgt.”（一切发生着的东西都预设某种东西，它按规则继之而来。）",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "B232",
                            "text_raw": "据 1787 年第二版（B 版）与 Akademie-Ausgabe Bd. III 公版文本对齐。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "aa",
                "title_orig": "Kritik der reinen Vernunft",
                "title_zh": "纯粹理性批判（中译对照参考）",
                "matched_anchor": "B232",
                "passages": [
                    {
                        "canonical_anchor": "B232",
                        "text_raw": "按因果律的时间相继原理：一切变化都按照原因和结果的联结律发生。",
                        "is_match": True,
                    }
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "B232",
                            "text_raw": "Veränderung（变化）在康德术语中专指同一持存实体状态之更替；B 版把“按规则相继”明确改写为“按因果联结律发生”。",
                        }
                    ],
                },
            },
        ],
    },
    "kant:krv#B237": {
        "scholar_id": "kant",
        "work_key": "kant:krv",
        "anchor": "B237",
        "editions": [
            {
                "edition_id": "1787-de",
                "edition_tier": "critical_open",
                "language": "de",
                "citation_scheme": "aa",
                "title_orig": "Kritik der reinen Vernunft",
                "title_zh": "纯粹理性批判（1787 年 B 版德文原典）",
                "matched_anchor": "B237",
                "biblio": {
                    "title_orig": "Kritik der reinen Vernunft",
                    "title_zh": "纯粹理性批判",
                    "place": "Riga",
                    "publisher": "Johann Friedrich Hartknoch",
                    "year": "1787",
                },
                "passages": [
                    {
                        "canonical_anchor": "A190/B235",
                        "text_raw": "Die Apprehension des Mannigfaltigen der Erscheinung ist jederzeit sukzessiv. Die Vorstellungen der Teile folgen auf einander.",
                        "is_match": False,
                    },
                    {
                        "canonical_anchor": "A192/B237",
                        "text_raw": "Zum Beispiel die Apprehension des Mannigfaltigen in der Erscheinung eines Hauses, das vor mir steht, ist sukzessiv. Nun ist die Frage: ob das Mannigfaltige dieses Hauses selbst auch in sich sukzessiv sei, welches freilich niemand zugeben wird.",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "A192/B237–238",
                        "text_raw": "Ich sehe z.B. ein Schiff den Strom hinabtreiben. Meine Wahrnehmung seiner Stelle unterhalb, folgt auf die Wahrnehmung der Stelle desselben oberhalb dem Laufe des Flusses, und es ist unmöglich, daß in der Apprehension dieser Erscheinung das Schiff zuerst unterhalb, nachher aber oberhalb des Stromes wahrgenommen werden sollte.",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "A192/B237",
                            "canonical_anchor": "B237",
                            "text_raw": "“房屋”与“顺流之船”对比段在 1781 年 A 版（A192）与 1787 年 B 版（B237–B238）原文几乎完全一致。",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "B237",
                            "text_raw": "此段构成康德第二类比的核心先验论证：主观领会（Apprehension）总是前后相继的，但只有不可逆的客观相继才需预设因果律作为先验规则。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "aa",
                "title_orig": "Kritik der reinen Vernunft",
                "title_zh": "纯粹理性批判（中译对照参考）",
                "matched_anchor": "B237",
                "passages": [
                    {
                        "canonical_anchor": "A192/B237",
                        "text_raw": "例如，对我面前一座房屋的现象中的杂多之领会是相继的。现在问题是：这座房屋本身的杂多在自身中是否也是相继的？这当然没有人会承认。",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "A192/B237–238",
                        "text_raw": "再如我看见一艘船顺流而下。我对它处于下游位置的知觉，紧随在先对它处于上游位置的知觉之后；而在这一现象的领会中，绝不可能先知觉到船在下游、然后再知觉到船在上游。",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "B237",
                            "text_raw": "Apprehension（领会）指直观中表象的逐次把握；“不可逆性（Unmöglichkeit, die Ordnung umzukehren）”是康德区分主观时间流与客观事件的认识论枢轴。",
                        }
                    ],
                },
            },
        ],
    },
    "russell:cause1913#p.1": {
        "scholar_id": "russell",
        "work_key": "russell:cause1913",
        "anchor": "p. 1",
        "editions": [
            {
                "edition_id": "pas-13",
                "edition_tier": "critical_open",
                "language": "en",
                "citation_scheme": "journal",
                "title_orig": "On the Notion of Cause",
                "title_zh": "论原因概念（Proceedings of the Aristotelian Society 13, pp. 1–26）",
                "matched_anchor": "p. 1",
                "biblio": {
                    "title_orig": "On the Notion of Cause",
                    "title_zh": "论原因概念",
                    "journal": "Proceedings of the Aristotelian Society",
                    "volume": "13",
                    "year": "1912–13",
                    "pages": "1–26",
                },
                "passages": [
                    {
                        "canonical_anchor": "p. 1 ¶1",
                        "text_raw": "All philosophers, of every school, imagine that causation is one of the fundamental axioms or postulates of science, yet, oddly enough, in advanced sciences such as gravitational astronomy, the word 'cause' never occurs.",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "p. 1 ¶2",
                        "text_raw": "The law of causality, I believe, like much that passes muster among philosophers, is a relic of a bygone age, surviving, like the monarchy, only because it is erroneously supposed to do no harm.",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [
                        {
                            "note_marker": "PAS 1912–13",
                            "canonical_anchor": "p. 1",
                            "text_raw": "首发于 Proceedings of the Aristotelian Society, New Series, Vol. 13 (1912–1913), pp. 1–26（已入公有领域）；后收入 Mysticism and Logic (1918)。",
                        }
                    ],
                    "editorial": [
                        {
                            "note_marker": "ed.",
                            "canonical_anchor": "p. 1",
                            "text_raw": "本条目展示 ScholarEngine 对学术期刊论文按卷期与页码（p. 1）锚定核验的效果；在本地研究时，版权期内的期刊 PDF 经 Zotero 7 / MinerU 入库后亦可点击核验并生成 zotero:// 页码回跳。",
                        }
                    ],
                    "translator": [],
                },
            },
            {
                "edition_id": "demo-zh",
                "edition_tier": "public_domain_fallback",
                "language": "zh",
                "citation_scheme": "journal",
                "title_orig": "On the Notion of Cause",
                "title_zh": "论原因概念（中译对照参考）",
                "matched_anchor": "p. 1",
                "passages": [
                    {
                        "canonical_anchor": "p. 1 ¶1",
                        "text_raw": "各派哲学家都设想因果律是科学的基本公理或公设之一；然而奇怪的是，在诸如引力天文学这类成熟科学中，“原因”一词从未出现。",
                        "is_match": True,
                    },
                    {
                        "canonical_anchor": "p. 1 ¶2",
                        "text_raw": "在我看来，因果律就像哲学家之间通行的许多观念一样，是过往时代的遗物；它之所以像君主制一样留存至今，仅仅因为人们错误地以为它无害。",
                        "is_match": False,
                    },
                ],
                "notes": {
                    "authorial": [],
                    "apparatus": [],
                    "editorial": [],
                    "translator": [
                        {
                            "note_marker": "译注",
                            "canonical_anchor": "p. 1",
                            "text_raw": "gravitational astronomy 指牛顿万有引力天文学；罗素后文（pp. 13–15）以微分方程刻画时间对称状态函数，作为现代因果消除论的经典起点。",
                        }
                    ],
                },
            },
        ],
    },
}


def build_demo(output_path: Path = DEFAULT_OUT, ledger_path: Path = DEFAULT_LEDGER) -> dict[str, Any]:
    return render_markdown_to_html(
        ledger_path,
        output_path=output_path,
        base_dir=ROOT,
        embed_sources=True,
        extra_sources=EXTRA_SOURCES,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build docs/demo.html from causality ledger.")
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="Output HTML file path (default: docs/demo.html)",
    )
    parser.add_argument(
        "--ledger",
        type=Path,
        default=DEFAULT_LEDGER,
        help="Source Markdown ledger path",
    )
    args = parser.parse_args()
    res = build_demo(output_path=args.out, ledger_path=args.ledger)
    print(res)


if __name__ == "__main__":
    main()
