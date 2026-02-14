import datetime as dt
import inspect
import logging
import re
import xml.etree.ElementTree as et

import httpx

from app.models.schemas import SourceItem

logger = logging.getLogger(__name__)


class ArxivClient:
    BASE_URL = "https://export.arxiv.org/api/query"
    MAX_QUERY_TERMS = 24
    MAX_QUERY_CHARS = 240
    MAX_ASCII_TERMS = 10
    MAX_ASCII_CHARS = 120

    async def search(self, query: str, max_results: int = 8) -> list[SourceItem]:
        candidates = self._build_query_candidates(query)

        async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
            last_error: Exception | None = None

            for index, search_query in enumerate(candidates):
                try:
                    return await self._search_once(client, search_query, max_results)
                except httpx.HTTPStatusError as exc:
                    status_code = exc.response.status_code if exc.response is not None else None
                    last_error = exc

                    should_retry_with_fallback = (
                        status_code is not None
                        and 500 <= status_code <= 599
                        and index < len(candidates) - 1
                    )
                    if should_retry_with_fallback:
                        logger.warning(
                            "ArXiv returned %s for candidate %s/%s, retrying next fallback",
                            status_code,
                            index + 1,
                            len(candidates),
                        )
                        continue
                    raise

            if last_error is not None:
                raise last_error
            return []

    async def _search_once(
        self,
        client: httpx.AsyncClient,
        search_query: str,
        max_results: int,
    ) -> list[SourceItem]:
        params = {
            "search_query": search_query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
        }

        response = await client.get(self.BASE_URL, params=params)
        raised = response.raise_for_status()
        if inspect.isawaitable(raised):
            await raised
        return self._parse_feed(response.text)

    def _build_query_candidates(self, query: str) -> list[str]:
        raw = self._build_raw_search_query(query)
        sanitized = self._build_sanitized_search_query(query)
        ascii_only = self._build_ascii_search_query(query)

        ordered = [raw, sanitized, ascii_only]
        dedup: list[str] = []
        for item in ordered:
            if item not in dedup:
                dedup.append(item)
        return dedup

    def _build_raw_search_query(self, query: str) -> str:
        compact = re.sub(r"\s+", " ", query).strip()
        return f"all:{compact}" if compact else "all:*"

    def _build_sanitized_search_query(self, query: str) -> str:
        compact = re.sub(r"[;|,，、:：]+", " ", query)
        compact = re.sub(r"\s+", " ", compact).strip()

        terms = re.findall(r"[A-Za-z0-9][A-Za-z0-9._+-]*|[\u4e00-\u9fff]{2,}", compact)
        dedup: list[str] = []
        seen: set[str] = set()
        for term in terms:
            key = term.lower()
            if key in seen:
                continue
            seen.add(key)
            dedup.append(term)
            if len(dedup) >= self.MAX_QUERY_TERMS:
                break

        if not dedup:
            fallback = re.sub(r"\s+", " ", query).strip()
            return f"all:{fallback}" if fallback else "all:*"

        merged = " ".join(dedup)
        if len(merged) > self.MAX_QUERY_CHARS:
            merged = merged[: self.MAX_QUERY_CHARS].rsplit(" ", 1)[0] or merged[: self.MAX_QUERY_CHARS]

        return f"all:{merged}"

    def _build_ascii_search_query(self, query: str) -> str:
        terms = re.findall(r"[A-Za-z][A-Za-z0-9._+-]{1,}", query)

        dedup: list[str] = []
        seen: set[str] = set()
        for term in terms:
            key = term.lower()
            if key in seen:
                continue
            seen.add(key)
            dedup.append(term)
            if len(dedup) >= self.MAX_ASCII_TERMS:
                break

        if not dedup:
            return self._build_sanitized_search_query(query)

        merged = " ".join(dedup)
        if len(merged) > self.MAX_ASCII_CHARS:
            merged = merged[: self.MAX_ASCII_CHARS].rsplit(" ", 1)[0] or merged[: self.MAX_ASCII_CHARS]

        return f"all:{merged}"

    def _parse_feed(self, xml_text: str) -> list[SourceItem]:
        root = et.fromstring(xml_text)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        entries = root.findall("a:entry", ns)

        sources: list[SourceItem] = []
        total = max(len(entries), 1)
        for index, entry in enumerate(entries):
            title = self._get_text(entry, "a:title", ns)
            summary = self._get_text(entry, "a:summary", ns)
            published = self._get_text(entry, "a:published", ns)
            link = self._get_id(entry, ns)
            authors = [a.text.strip() for a in entry.findall("a:author/a:name", ns) if a.text]

            year = None
            try:
                year = dt.datetime.fromisoformat(published.replace("Z", "+00:00")).year
            except ValueError:
                year = None

            relevance = round(max(0.05, 1 - index / total), 3)
            if title and link:
                sources.append(
                    SourceItem(
                        title=title,
                        authors=authors,
                        year=year,
                        venue="arXiv",
                        url=link,
                        citation_count=None,
                        relevance_score=relevance,
                        summary=summary,
                    )
                )

        logger.debug("Parsed %s entries from ArXiv feed", len(sources))
        return sources

    @staticmethod
    def _get_text(entry: et.Element, xpath: str, ns: dict[str, str]) -> str:
        node = entry.find(xpath, ns)
        return node.text.strip().replace("\n", " ") if node is not None and node.text else ""

    @staticmethod
    def _get_id(entry: et.Element, ns: dict[str, str]) -> str:
        node = entry.find("a:id", ns)
        return node.text.strip() if node is not None and node.text else ""
