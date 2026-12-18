"""Pydantic configuration models for ScholarEngine manifests and global settings."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field


EditionTier = Literal[
    "critical_open",
    "private_authoritative",
    "public_domain_fallback",
    "secondary_literature",
]

NoteLayer = Literal["authorial", "apparatus", "editorial", "translator"]

WorkCategory = Literal[
    "core_treatise",
    "minor_work",
    "lectures",
    "correspondence",
    "nachlass",
    "secondary",
]

DEFAULT_CATEGORY_PRIORITY: dict[str, int] = {
    "core_treatise": 100,
    "minor_work": 80,
    "lectures": 60,
    "correspondence": 50,
    "nachlass": 40,
    "secondary": 20,
}


class DisplayName(BaseModel):
    zh: str = ""
    orig: str = ""
    en: str = ""


class CitationConfig(BaseModel):
    strip_whitespace: bool = True
    lowercase: bool = True
    fallback_section_granularity: bool = False


class QaThresholds(BaseModel):
    min_anchor_coverage: float = 0.85
    max_empty_passage_ratio: float = 0.02
    sample_spot_check: int = 15


class IndexingConfig(BaseModel):
    fts_strip_diacritics: list[str] = Field(default_factory=lambda: ["grc", "la"])
    zh_opencc_profile: str | None = "t2s"
    qa_thresholds: QaThresholds = Field(default_factory=QaThresholds)


class TermGlossaryEntry(BaseModel):
    orig: str
    variants: list[str] = Field(default_factory=list)
    translit: str = ""
    en: list[str] = Field(default_factory=list)
    zh: list[str] = Field(default_factory=list)
    note: str | None = None


class TeiOptions(BaseModel):
    anchor_xpath: str | None = None
    extract_speaker_tags: bool = True


class MineruPostprocConfig(BaseModel):
    model_source: str = "modelscope"
    backend: str = "pipeline"
    margin_anchor_regex: str | None = None
    strip_anchor_from_text: bool = False
    footnote_marker_regex: str | None = None
    merge_cross_page_footnotes: bool = True
    toc_heading_regex: str | None = None
    skip_page_ranges: list[list[int]] = Field(default_factory=list)
    page_offset: int = 0


class BiblioMeta(BaseModel):
    model_config = ConfigDict(extra="allow")

    author_en: str | None = None
    author_zh: str | None = None
    nationality_zh: str | None = None
    title_orig: str | None = None
    title_zh: str | None = None
    translator: str | None = None
    editor: str | None = None
    publisher: str | None = None
    place: str | None = None
    year: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    work_key: str
    edition_id: str
    edition_tier: EditionTier
    language: str
    adapter: str
    title_orig: str | None = None
    title_zh: str | None = None
    citation_scheme: str | None = None

    # Git / remote TEI or KRP fields
    repo: str | None = None
    git_ref: str = "master"
    file_glob: str | None = None

    # Local file fields
    local_path: str | None = None

    # Zotero integration
    zotero_item_key: str | None = None
    zotero_collection_name: str | None = None

    # Notes & anchors
    default_note_layer: NoteLayer = "editorial"
    margin_anchor_regex: str | None = None

    # Work canonical hierarchy & retrieval priority
    work_category: WorkCategory | None = None
    work_priority: int | None = None
    biblio: BiblioMeta | None = None

    # Adapter-specific options
    tei_options: TeiOptions = Field(default_factory=TeiOptions)
    mineru_postproc: MineruPostprocConfig | None = None

    @property
    def work_id(self) -> str:
        return f"{self.work_key}:{self.edition_id}"

    @property
    def effective_work_category(self) -> str:
        if self.work_category is not None:
            return self.work_category
        if self.edition_tier == "secondary_literature":
            return "secondary"
        return "core_treatise"

    @property
    def effective_work_priority(self) -> int:
        if self.work_priority is not None:
            return max(1, min(100, int(self.work_priority)))
        return DEFAULT_CATEGORY_PRIORITY.get(self.effective_work_category, 100)

    @property
    def effective_margin_anchor_regex(self) -> str | None:
        if self.mineru_postproc and self.mineru_postproc.margin_anchor_regex:
            return self.mineru_postproc.margin_anchor_regex
        return self.margin_anchor_regex


class ScholarManifest(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: str = "2.2"
    scholar_id: str
    display_name: DisplayName
    primary_languages: list[str] = Field(default_factory=list)
    secondary_languages: list[str] = Field(default_factory=list)
    citation_scheme: str = "author-year-page"
    citation_config: CitationConfig = Field(default_factory=CitationConfig)
    indexing: IndexingConfig = Field(default_factory=IndexingConfig)
    term_glossary: list[TermGlossaryEntry] = Field(default_factory=list)
    sources: list[SourceConfig] = Field(default_factory=list)


def resolve_scholar_dir(scholar_id: str, base_dir: Path | None = None) -> Path:
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    return root / "scholars" / scholar_id


def load_manifest(scholar_id: str, base_dir: Path | None = None) -> ScholarManifest:
    manifest_path = resolve_scholar_dir(scholar_id, base_dir) / "manifest.yaml"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    data: dict[str, Any] = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    return ScholarManifest.model_validate(data)


def load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
