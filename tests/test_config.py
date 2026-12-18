"""Validate template and authoritative Plato sample manifest against Pydantic config."""

from __future__ import annotations

from pathlib import Path

import yaml

from scholar_engine.config import ScholarManifest


REPO_ROOT = Path(__file__).parent.parent


def test_plato_sample_manifest_validates() -> None:
    sample_path = REPO_ROOT / "scholars" / "_template" / "plato_sample.yaml"
    data = yaml.safe_load(sample_path.read_text(encoding="utf-8"))
    manifest = ScholarManifest.model_validate(data)

    assert manifest.scholar_id == "plato"
    assert manifest.citation_scheme == "stephanus"
    assert manifest.citation_config.fallback_section_granularity is True
    assert len(manifest.term_glossary) == 12
    assert len(manifest.sources) == 9
    assert manifest.sources[0].work_id == "plato:euthyphro:burnet-grc"
