"""Rate-limited compliant discovery adapter for PhilArchive OAI-PMH and SEP metadata.

Strictly marked as `secondary_literature`. Loads endpoints from registry/sources.yaml
and uses namespace-agnostic XML localname parsing via lxml.
"""

from __future__ import annotations

import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lxml import etree

from scholar_engine.config import load_yaml_file


def _local(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.split("}", 1)[1] if "}" in tag else tag


@dataclass(slots=True)
class DiscoveredPaper:
    identifier: str
    title: str
    creators: list[str]
    date: str | None
    description: str
    url: str | None
    source: str = "philarchive_oai"
    edition_tier: str = "secondary_literature"


def parse_oai_pmh_records(xml_bytes: bytes) -> list[DiscoveredPaper]:
    """Parse OAI-PMH Dublin Core XML response into DiscoveredPaper records."""
    parser = etree.XMLParser(recover=True)
    root = etree.fromstring(xml_bytes, parser=parser)
    records: list[DiscoveredPaper] = []

    for rec in root.iter():
        if _local(rec.tag) != "record":
            continue
        header_id = ""
        title = ""
        creators: list[str] = []
        date: str | None = None
        desc = ""
        url: str | None = None

        for el in rec.iter():
            name = _local(el.tag)
            txt = (el.text or "").strip()
            if not txt:
                continue
            if name == "identifier":
                if not header_id and not txt.startswith(("http:", "https:")):
                    header_id = txt
                elif txt.startswith(("http:", "https:")) and url is None:
                    url = txt
            elif name == "title" and not title:
                title = txt
            elif name == "creator":
                creators.append(txt)
            elif name == "date" and date is None:
                date = txt
            elif name == "description" and not desc:
                desc = txt

        if not title:
            continue
        records.append(
            DiscoveredPaper(
                identifier=header_id or (url or title),
                title=title,
                creators=creators,
                date=date,
                description=desc,
                url=url,
            )
        )
    return records


def resolve_registry_endpoint(source_id: str, base_dir: Path | None = None) -> str:
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    reg = load_yaml_file(root / "registry" / "sources.yaml")
    for entry in reg.get("tiers", {}).get("tier_2_api_discovery", []):
        if entry.get("id") == source_id and entry.get("endpoint"):
            return str(entry["endpoint"])
    raise ValueError(f"Endpoint for '{source_id}' not found in registry/sources.yaml")


class PhilArchiveOaiClient:
    """Rate-limited OAI-PMH client for PhilArchive (default <= 0.5 req/sec)."""

    def __init__(
        self,
        endpoint: str | None = None,
        *,
        base_dir: Path | None = None,
        rate_limit_rps: float = 0.5,
        timeout: float = 15.0,
    ) -> None:
        self.endpoint = endpoint or resolve_registry_endpoint("philarchive-oai", base_dir=base_dir)
        self.min_interval = 1.0 / max(0.1, rate_limit_rps)
        self.timeout = timeout
        self._last_request_ts = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request_ts = time.monotonic()

    def list_records(
        self,
        *,
        from_date: str | None = None,
        set_spec: str | None = None,
        keyword: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        self._throttle()
        params: dict[str, str] = {"verb": "ListRecords", "metadataPrefix": "oai_dc"}
        if from_date:
            params["from"] = from_date
        if set_spec:
            params["set"] = set_spec
        url = f"{self.endpoint}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "ScholarEngine/2.1"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            xml_bytes = resp.read()

        papers = parse_oai_pmh_records(xml_bytes)
        if keyword:
            kw = keyword.lower()
            papers = [
                p
                for p in papers
                if kw in p.title.lower()
                or kw in p.description.lower()
                or any(kw in c.lower() for c in p.creators)
            ]
        return [
            {
                "identifier": p.identifier,
                "title": p.title,
                "creators": p.creators,
                "date": p.date,
                "description": p.description[:300],
                "url": p.url,
                "source": p.source,
                "edition_tier": p.edition_tier,
            }
            for p in papers[:limit]
        ]
