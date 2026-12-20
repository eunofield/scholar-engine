"""Rate-limited compliant discovery adapter for PhilArchive OAI-PMH and SEP metadata.

Strictly marked as `secondary_literature`. Loads endpoints from registry/sources.yaml
and uses namespace-agnostic XML localname / lxml.html parsing.
"""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lxml import etree
from lxml import html as lxml_html

from scholar_engine.config import load_yaml_file


_SEP_ENTRY_RE = re.compile(r"(?:^|/)entries/([a-zA-Z0-9_-]+)/?$")
_TRAILING_PARENS_RE = re.compile(r"\(([^()]+)\)\s*$")
_AUTHOR_SPLIT_RE = re.compile(r"\s+(?:and|&)\s+|,\s+")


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


def parse_sep_contents_html(
    html_bytes: bytes,
    base_url: str = "https://plato.stanford.edu",
) -> list[DiscoveredPaper]:
    """Parse SEP contents.html index into deduplicated DiscoveredPaper entries."""
    doc = lxml_html.fromstring(html_bytes)
    seen: set[str] = set()
    papers: list[DiscoveredPaper] = []

    for anchor in doc.xpath("//a[@href]"):
        href = str(anchor.get("href") or "").strip()
        m_entry = _SEP_ENTRY_RE.search(href)
        if not m_entry:
            continue
        slug = m_entry.group(1)
        identifier = f"sep:{slug}"
        if identifier in seen:
            continue
        title = " ".join("".join(anchor.itertext()).split())
        if not title:
            continue
        seen.add(identifier)

        creators: list[str] = []
        parent = anchor.getparent()
        while parent is not None and parent.tag.lower() not in ("li", "p", "div", "body"):
            parent = parent.getparent()
        if parent is not None and parent.tag.lower() == "li":
            full_li = " ".join("".join(parent.itertext()).split())
            m_auth = _TRAILING_PARENS_RE.search(full_li)
            if m_auth:
                raw_authors = m_auth.group(1).strip()
                creators = [a.strip() for a in _AUTHOR_SPLIT_RE.split(raw_authors) if a.strip()]

        full_url = urllib.parse.urljoin(base_url.rstrip("/") + "/", href)
        papers.append(
            DiscoveredPaper(
                identifier=identifier,
                title=title,
                creators=creators,
                date=None,
                description=f"Stanford Encyclopedia of Philosophy entry: {slug}",
                url=full_url,
                source="sep_index",
                edition_tier="secondary_literature",
            )
        )
    return papers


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
            headers={"User-Agent": "ScholarEngine/2.3"},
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


class SepSearchClient:
    """Rate-limited Stanford Encyclopedia of Philosophy index client with optional local cache."""

    def __init__(
        self,
        endpoint: str | None = None,
        *,
        base_dir: Path | None = None,
        rate_limit_rps: float = 0.25,
        timeout: float = 15.0,
        cache_ttl_sec: int = 86400,
    ) -> None:
        self.root = Path(base_dir) if base_dir is not None else Path.cwd()
        if endpoint:
            self.endpoint = endpoint.rstrip("/")
        else:
            try:
                self.endpoint = resolve_registry_endpoint("sep-index", base_dir=self.root).rstrip("/")
            except ValueError:
                self.endpoint = "https://plato.stanford.edu"
        self.min_interval = 1.0 / max(0.1, rate_limit_rps)
        self.timeout = timeout
        self.cache_ttl_sec = cache_ttl_sec
        self._last_request_ts = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request_ts = time.monotonic()

    def _fetch_contents_html(self, *, use_cache: bool = True) -> bytes:
        cache_path = self.root / ".cache" / "sep_contents.html"
        if use_cache and cache_path.exists():
            age = time.time() - cache_path.stat().st_mtime
            if age <= self.cache_ttl_sec:
                return cache_path.read_bytes()

        self._throttle()
        url = f"{self.endpoint}/contents.html"
        req = urllib.request.Request(url, headers={"User-Agent": "ScholarEngine/2.3"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            raw = resp.read()
        if use_cache:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(raw)
        return raw

    def search(self, keyword: str, *, limit: int = 20, use_cache: bool = True) -> list[dict[str, Any]]:
        html_bytes = self._fetch_contents_html(use_cache=use_cache)
        papers = parse_sep_contents_html(html_bytes, base_url=self.endpoint)
        q_clean = keyword.strip().lower()
        if not q_clean:
            scored = [(0, p) for p in papers]
        else:
            tokens = [t for t in q_clean.split() if t]
            scored = []
            for p in papers:
                title_l = p.title.lower()
                id_l = p.identifier.lower()
                creators_l = " ".join(p.creators).lower()
                haystack = f"{title_l} {id_l} {creators_l}"
                if q_clean in title_l:
                    scored.append((0, p))
                elif q_clean in id_l or q_clean in creators_l:
                    scored.append((1, p))
                elif tokens and all(tok in haystack for tok in tokens):
                    scored.append((2, p))
            scored.sort(key=lambda pair: (pair[0], pair[1].title.lower()))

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
            for _, p in scored[:limit]
        ]


def discover_secondary_literature(
    query: str,
    *,
    source: str = "all",
    from_date: str | None = None,
    set_spec: str | None = None,
    limit: int = 10,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Query SEP and/or PhilArchive OAI-PMH while keeping partial failures non-fatal."""
    if source not in ("sep", "philarchive", "all"):
        raise ValueError(f"Unsupported discovery source '{source}'. Expected 'sep', 'philarchive', or 'all'.")

    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    if source in ("sep", "all"):
        try:
            sep_client = SepSearchClient(base_dir=base_dir)
            results.extend(sep_client.search(query, limit=limit))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, etree.Error) as exc:
            errors.append({"source": "sep_index", "error": str(exc)})

    if source in ("philarchive", "all"):
        try:
            pa_client = PhilArchiveOaiClient(base_dir=base_dir)
            results.extend(
                pa_client.list_records(
                    from_date=from_date,
                    set_spec=set_spec,
                    keyword=query,
                    limit=limit,
                )
            )
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, etree.Error) as exc:
            errors.append({"source": "philarchive_oai", "error": str(exc)})

    return {
        "query": query,
        "source": source,
        "edition_tier": "secondary_literature",
        "total_results": len(results[: limit if source != "all" else limit * 2]),
        "results": results[: limit if source != "all" else limit * 2],
        "errors": errors,
    }
