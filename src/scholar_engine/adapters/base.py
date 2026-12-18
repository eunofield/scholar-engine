"""Unified adapter interface for ScholarEngine corpus ingestion."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from scholar_engine.config import ScholarManifest, SourceConfig
from scholar_engine.db.store import NoteRecord, PassageRecord, TocNodeRecord, WorkRecord


@dataclass(slots=True)
class ParsedWorkBundle:
    work: WorkRecord
    toc_nodes: list[TocNodeRecord] = field(default_factory=list)
    passages: list[PassageRecord] = field(default_factory=list)
    notes: list[NoteRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class BaseAdapter(ABC):
    """All corpus adapters normalize their source format into a ParsedWorkBundle."""

    adapter_name: str = "base"

    @abstractmethod
    def parse(
        self,
        source: SourceConfig,
        manifest: ScholarManifest,
        scholar_dir: Path,
        *,
        file_path: Path | None = None,
    ) -> ParsedWorkBundle:
        """Parse a source into normalized WorkRecord, ToC, Passages, and Notes."""
        raise NotImplementedError
