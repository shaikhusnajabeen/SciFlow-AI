"""Real scientific literature retrieval service (OpenAlex, Crossref, Semantic Scholar).

Strict integrity guarantees:
- Returns ONLY real API records (never fabricates titles, authors, DOIs, or abstracts).
- Reconstructs OpenAlex inverted-index abstracts accurately when present.
- Handles unavailable APIs, rate limits (HTTP 429), and timeouts gracefully.
- Deduplicates papers by normalized DOI first, then normalized title.
- Ranks results transparently using query-term overlap (plus citation counts when available).
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.agents.base import extract_keywords
from app.agents.literature_agent import LiteratureRetriever
from app.core.settings import Settings, settings

logger = logging.getLogger(__name__)

OPENALEX_URL = "https://api.openalex.org/works"
CROSSREF_URL = "https://api.crossref.org/works"
SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"


def _normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    cleaned = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip()
    return cleaned or None


def _normalize_title(title: str | None) -> str:
    if not title:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _strip_markup(text: str | None) -> str | None:
    if not text:
        return None
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def _reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str | None:
    """Reconstruct plain-text abstract from OpenAlex's word->positions map."""
    if not isinstance(inverted_index, dict) or not inverted_index:
        return None
    positions: dict[int, str] = {}
    for word, idxs in inverted_index.items():
        if not isinstance(idxs, list):
            continue
        for pos in idxs:
            if isinstance(pos, int) and pos >= 0:
                positions[pos] = str(word)
    if not positions:
        return None
    ordered = [positions[k] for k in sorted(positions.keys())]
    return " ".join(ordered).strip() or None


def _compute_relevance(
    query_terms: set[str],
    title: str,
    abstract: str | None,
    citation_count: int | None = None,
) -> dict[str, Any]:
    title_l = title.lower()
    abstract_l = (abstract or "").lower()
    title_hits = sorted(term for term in query_terms if term in title_l)
    abstract_hits = sorted(term for term in query_terms if term not in title_hits and term in abstract_l)
    total_terms = max(1, len(query_terms))
    # Weighted lexical overlap: title matches count more than abstract-only matches.
    score = (len(title_hits) * 1.5 + len(abstract_hits) * 0.75) / (total_terms * 1.5)
    score = round(min(1.0, score), 4)
    return {
        "relevance_score": score,
        "matched_title_terms": title_hits,
        "matched_abstract_terms": abstract_hits,
        "abstract_available": bool(abstract),
        "citation_count": citation_count,
        "ranking_method": "lexical_overlap_title_weighted",
    }


def _deduplicate_papers(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate by normalized DOI first, then normalized title, keeping richer metadata."""
    by_key: dict[str, dict[str, Any]] = {}
    ordered_keys: list[str] = []

    def richness(item: dict[str, Any]) -> int:
        return sum(
            1
            for field in (
                item.get("abstract"),
                item.get("doi"),
                item.get("publication_year"),
                item.get("venue"),
                item.get("source_url"),
            )
            if field
        ) + (1 if item.get("authors") else 0)

    for paper in papers:
        norm_doi = _normalize_doi(paper.get("doi"))
        norm_title = _normalize_title(paper.get("title"))
        key = f"doi:{norm_doi}" if norm_doi else f"title:{norm_title}"
        if not norm_doi and not norm_title:
            continue
        if key not in by_key:
            by_key[key] = paper
            ordered_keys.append(key)
        elif richness(paper) > richness(by_key[key]):
            by_key[key] = paper

    return [by_key[k] for k in ordered_keys]


class LiteratureService:
    """Multi-source scientific literature client (OpenAlex, Crossref, Semantic Scholar)."""

    def __init__(
        self,
        app_settings: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = app_settings or settings
        self._external_client = http_client

    def _build_headers(self, source: str) -> dict[str, str]:
        email = (self._settings.LITERATURE_CONTACT_EMAIL or "").strip()
        ua = "SciFlowAI-ResearchPlatform/0.3.0"
        if email:
            ua += f" (mailto:{email})"
        headers = {"User-Agent": ua, "Accept": "application/json"}
        if source == "semantic_scholar" and self._settings.SEMANTIC_SCHOLAR_API_KEY:
            headers["x-api-key"] = self._settings.SEMANTIC_SCHOLAR_API_KEY.strip()
        return headers

    def build_search_terms(self, research_question: str, max_terms: int = 6) -> list[str]:
        terms = extract_keywords(research_question, max_keywords=max_terms)
        return terms if terms else [research_question.strip()]

    def _get_json(self, client: httpx.Client, url: str, params: dict[str, Any], source: str) -> dict[str, Any]:
        resp = client.get(url, params=params, headers=self._build_headers(source))
        if resp.status_code == 429:
            raise RuntimeError(f"{source} rate limit reached (HTTP 429).")
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError(f"{source} returned unexpected non-object JSON payload.")
        return data

    def _search_openalex(self, client: httpx.Client, query: str, limit: int, q_terms: set[str]) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"search": query, "per-page": max(1, min(limit, 25))}
        if self._settings.LITERATURE_CONTACT_EMAIL:
            params["mailto"] = self._settings.LITERATURE_CONTACT_EMAIL.strip()
        data = self._get_json(client, OPENALEX_URL, params, "openalex")
        results: list[dict[str, Any]] = []
        for work in data.get("results") or []:
            if not isinstance(work, dict):
                continue
            title = str(work.get("title") or work.get("display_name") or "").strip()
            if not title:
                continue
            abstract = _reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
            authors = [
                str((auth.get("author") or {}).get("display_name")).strip()
                for auth in (work.get("authorships") or [])
                if isinstance(auth, dict) and (auth.get("author") or {}).get("display_name")
            ]
            doi = _normalize_doi(work.get("doi"))
            primary_loc = work.get("primary_location") or {}
            source_obj = primary_loc.get("source") or {} if isinstance(primary_loc, dict) else {}
            venue = source_obj.get("display_name") if isinstance(source_obj, dict) else None
            source_url = (
                primary_loc.get("landing_page_url")
                if isinstance(primary_loc, dict) and primary_loc.get("landing_page_url")
                else (f"https://doi.org/{doi}" if doi else work.get("id"))
            )
            year = work.get("publication_year")
            citations = work.get("cited_by_count") if isinstance(work.get("cited_by_count"), int) else None
            results.append(
                {
                    "paper_id": str(work.get("id") or (f"doi:{doi}" if doi else title)),
                    "title": title,
                    "authors": authors,
                    "abstract": abstract,
                    "publication_year": int(year) if isinstance(year, int) else None,
                    "doi": doi,
                    "source": "openalex",
                    "source_url": str(source_url) if source_url else None,
                    "venue": str(venue) if venue else None,
                    "relevance_information": _compute_relevance(q_terms, title, abstract, citations),
                }
            )
        return results

    def _search_crossref(self, client: httpx.Client, query: str, limit: int, q_terms: set[str]) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"query": query, "rows": max(1, min(limit, 25))}
        if self._settings.LITERATURE_CONTACT_EMAIL:
            params["mailto"] = self._settings.LITERATURE_CONTACT_EMAIL.strip()
        data = self._get_json(client, CROSSREF_URL, params, "crossref")
        items = (data.get("message") or {}).get("items") or []
        results: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            titles = item.get("title") or []
            title = str(titles[0]).strip() if titles else ""
            if not title:
                continue
            abstract = _strip_markup(item.get("abstract"))
            authors: list[str] = []
            for author in item.get("author") or []:
                if not isinstance(author, dict):
                    continue
                given = str(author.get("given") or "").strip()
                family = str(author.get("family") or "").strip()
                full = f"{given} {family}".strip()
                if full:
                    authors.append(full)
            doi = _normalize_doi(item.get("DOI"))
            year = None
            for date_key in ("published-print", "published-online", "issued", "created"):
                parts = ((item.get(date_key) or {}).get("date-parts") or [[]])[0]
                if parts and isinstance(parts[0], int):
                    year = parts[0]
                    break
            containers = item.get("container-title") or []
            venue = str(containers[0]).strip() if containers else None
            citations = item.get("is-referenced-by-count")
            citations_int = citations if isinstance(citations, int) else None
            source_url = item.get("URL") or (f"https://doi.org/{doi}" if doi else None)
            results.append(
                {
                    "paper_id": f"crossref:{doi}" if doi else f"crossref:{_normalize_title(title)[:64]}",
                    "title": title,
                    "authors": authors,
                    "abstract": abstract,
                    "publication_year": year,
                    "doi": doi,
                    "source": "crossref",
                    "source_url": str(source_url) if source_url else None,
                    "venue": venue,
                    "relevance_information": _compute_relevance(q_terms, title, abstract, citations_int),
                }
            )
        return results

    def _search_semantic_scholar(
        self,
        client: httpx.Client,
        query: str,
        limit: int,
        q_terms: set[str],
    ) -> list[dict[str, Any]]:
        params = {
            "query": query,
            "limit": max(1, min(limit, 20)),
            "fields": "paperId,title,authors,abstract,year,externalIds,url,venue,citationCount",
        }
        data = self._get_json(client, SEMANTIC_SCHOLAR_URL, params, "semantic_scholar")
        results: list[dict[str, Any]] = []
        for item in data.get("data") or []:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            if not title:
                continue
            abstract = str(item.get("abstract") or "").strip() or None
            authors = [
                str(a.get("name")).strip()
                for a in (item.get("authors") or [])
                if isinstance(a, dict) and a.get("name")
            ]
            ext_ids = item.get("externalIds") or {}
            doi = _normalize_doi(ext_ids.get("DOI") if isinstance(ext_ids, dict) else None)
            year = item.get("year")
            citations = item.get("citationCount")
            citations_int = citations if isinstance(citations, int) else None
            results.append(
                {
                    "paper_id": str(item.get("paperId") or (f"doi:{doi}" if doi else title)),
                    "title": title,
                    "authors": authors,
                    "abstract": abstract,
                    "publication_year": int(year) if isinstance(year, int) else None,
                    "doi": doi,
                    "source": "semantic_scholar",
                    "source_url": str(item.get("url") or (f"https://doi.org/{doi}" if doi else "")) or None,
                    "venue": str(item.get("venue")).strip() or None if item.get("venue") else None,
                    "relevance_information": _compute_relevance(q_terms, title, abstract, citations_int),
                }
            )
        return results

    def search_papers(
        self,
        query: str,
        *,
        sources: list[str] | None = None,
        limit_per_source: int | None = None,
        max_results: int = 15,
    ) -> dict[str, Any]:
        """Search configured scholarly APIs, deduplicate, rank, and capture per-source warnings."""
        clean_query = query.strip()
        if not clean_query:
            return {
                "query": "",
                "search_terms": [],
                "papers": [],
                "sources_queried": [],
                "source_errors": ["Search query cannot be empty."],
            }

        requested_sources = sources or ["openalex", "crossref", "semantic_scholar"]
        limit = limit_per_source or self._settings.LITERATURE_MAX_RESULTS_PER_SOURCE
        search_terms = self.build_search_terms(clean_query)
        q_terms = set(search_terms)
        timeout = httpx.Timeout(float(self._settings.LITERATURE_TIMEOUT_SECONDS))

        collected: list[dict[str, Any]] = []
        source_errors: dict[str, str] = {}
        sources_queried: list[str] = []

        client_ctx = (
            self._external_client
            if self._external_client is not None
            else httpx.Client(timeout=timeout, follow_redirects=True)
        )
        should_close = self._external_client is None
        try:
            for src in requested_sources:
                src_l = src.strip().lower()
                if src_l not in {"openalex", "crossref", "semantic_scholar"}:
                    source_errors[src] = f"Unsupported source '{src}'."
                    continue
                sources_queried.append(src_l)
                try:
                    if src_l == "openalex":
                        collected.extend(self._search_openalex(client_ctx, clean_query, limit, q_terms))
                    elif src_l == "crossref":
                        collected.extend(self._search_crossref(client_ctx, clean_query, limit, q_terms))
                    elif src_l == "semantic_scholar":
                        collected.extend(self._search_semantic_scholar(client_ctx, clean_query, limit, q_terms))
                except httpx.TimeoutException:
                    source_errors[src_l] = f"Request timed out after {self._settings.LITERATURE_TIMEOUT_SECONDS}s."
                except httpx.HTTPError as exc:
                    source_errors[src_l] = f"Network/HTTP error: {exc}"
                except Exception as exc:
                    logger.warning("Literature retrieval error (%s): %s", src_l, exc)
                    source_errors[src_l] = str(exc)
        finally:
            if should_close:
                client_ctx.close()

        deduped = _deduplicate_papers(collected)
        deduped.sort(
            key=lambda p: (
                (p.get("relevance_information") or {}).get("relevance_score", 0.0),
                (p.get("relevance_information") or {}).get("citation_count") or 0,
            ),
            reverse=True,
        )
        return {
            "query": clean_query,
            "search_terms": search_terms,
            "papers": deduped[:max_results],
            "total_before_dedup": len(collected),
            "duplicates_removed": max(0, len(collected) - len(deduped)),
            "sources_queried": sources_queried,
            "source_errors": source_errors,
        }


class MultiSourceLiteratureRetriever(LiteratureRetriever):
    """Adapter connecting ``LiteratureService`` directly to the Phase 2 Literature Agent."""

    def __init__(self, service: LiteratureService | None = None, sources: list[str] | None = None) -> None:
        self._service = service or LiteratureService()
        self._sources = sources
        self.last_source_errors: dict[str, str] = {}

    def search(self, queries: list[str], limit: int = 5) -> list[dict[str, Any]]:
        if not queries:
            return []
        result = self._service.search_papers(
            queries[0],
            sources=self._sources,
            limit_per_source=limit,
            max_results=max(limit, 10),
        )
        self.last_source_errors = dict(result.get("source_errors") or {})
        return list(result.get("papers") or [])


def get_literature_service() -> LiteratureService:
    return LiteratureService()
