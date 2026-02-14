import logging
from typing import Any

from app.core.config import get_settings
from app.models.schemas import SearchMode, SearchRequest, SearchResponse
from app.services.arxiv_client import ArxivClient
from app.services.cache_service import CacheService
from app.services.query_processor import QueryProcessor
from app.services.summarizer import Summarizer

logger = logging.getLogger(__name__)


class SearchService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.query_processor = QueryProcessor()
        self.arxiv = ArxivClient()
        self.summarizer = Summarizer()
        self.cache = CacheService()

    def _max_sources_by_mode(self, mode: SearchMode) -> int:
        mode_map = {
            SearchMode.fast: self.settings.fast_mode_max_sources,
            SearchMode.deep: self.settings.deep_mode_max_sources,
            SearchMode.full: self.settings.full_mode_max_sources,
        }
        return mode_map.get(mode, self.settings.full_mode_max_sources)

    async def search(self, payload: SearchRequest) -> SearchResponse:
        logger.info("Search request mode=%s domain=%s", payload.mode.value, payload.domain)

        enhanced = self.query_processor.enhance(
            query=payload.query,
            preferred_domain=payload.domain,
            history=payload.history,
        )

        cache_key = self.cache.build_key(
            {
                "query": payload.query,
                "mode": payload.mode.value,
                "domain": payload.domain,
                "time_range": payload.time_range,
                "source_types": payload.source_types,
                "history": payload.history[-2:],
            }
        )

        cached = self.cache.get(cache_key)
        if cached:
            logger.info("Search cache hit")
            cached_response = SearchResponse.model_validate(cached)
            cached_response.query_meta["cache_hit"] = True
            return cached_response

        warnings: list[str] = []
        sources = []
        try:
            sources = await self.arxiv.search(
                query=enhanced.expanded_query,
                max_results=self._max_sources_by_mode(payload.mode),
            )
            logger.info("ArXiv returned %s sources", len(sources))
        except Exception as exc:
            logger.warning("ArXiv request failed: %s", exc)
            warnings.append(f"ArXiv 请求失败，已降级为本地分析：{exc}")

        summary = self.summarizer.build_summary(payload.query, enhanced.domain, sources, payload.mode)
        key_points = self.summarizer.build_key_points(payload.query, sources)
        analysis = self.summarizer.build_analysis(payload.query, sources)
        related_topics = self.summarizer.build_related_topics(enhanced.domain)
        follow_ups = self.summarizer.build_follow_up_questions(enhanced.domain)
        outline = self.summarizer.build_outline(payload.query, enhanced.domain)
        mindmap = self.summarizer.build_mindmap(payload.query, related_topics)
        cost_meta = self.summarizer.estimate_token_usage(payload.query, sources, payload.mode)

        response = SearchResponse(
            summary=summary,
            key_points=key_points,
            detailed_analysis=analysis,
            sources=sources,
            related_topics=related_topics,
            follow_up_questions=follow_ups,
            outline=outline,
            mindmap_data=mindmap,
            query_meta={
                "domain": enhanced.domain,
                "expanded_query": enhanced.expanded_query,
                "matched_synonyms": enhanced.matched_terms,
                "parameters": enhanced.extracted_parameters,
                "warnings": warnings,
                "cache_hit": False,
            },
            cost_meta=cost_meta,
        )

        as_dict: dict[str, Any] = response.model_dump()
        if warnings:
            logger.info("Skip cache for degraded search response (warnings=%s)", len(warnings))
        else:
            self.cache.set(cache_key, as_dict)
        logger.info("Search completed with %s sources", len(sources))
        return response
