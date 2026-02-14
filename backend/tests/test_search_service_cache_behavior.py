import httpx
import pytest

from app.models.schemas import SearchMode, SearchRequest, SourceItem
from app.services.search_service import SearchService


@pytest.mark.asyncio
async def test_skip_cache_when_arxiv_degraded(monkeypatch: pytest.MonkeyPatch):
    service = SearchService()

    request = httpx.Request("GET", "https://export.arxiv.org/api/query")

    async def _raise_http_error(*, query: str, max_results: int = 8):
        raise httpx.HTTPStatusError(
            "server error",
            request=request,
            response=httpx.Response(500, request=request),
        )

    cache_set_called = False

    def _cache_set(_key: str, _value: dict):
        nonlocal cache_set_called
        cache_set_called = True

    monkeypatch.setattr(service.arxiv, "search", _raise_http_error)
    monkeypatch.setattr(service.cache, "set", _cache_set)

    payload = SearchRequest(
        query="北斗与GPS融合定位的PPP算法比较",
        mode=SearchMode.deep,
        domain="navigation",
        time_range="5y",
        source_types=[],
        history=[],
    )

    response = await service.search(payload)

    assert response.query_meta["warnings"]
    assert cache_set_called is False


@pytest.mark.asyncio
async def test_cache_when_arxiv_success(monkeypatch: pytest.MonkeyPatch):
    service = SearchService()

    async def _ok_search(*, query: str, max_results: int = 8):
        return [
            SourceItem(
                title="GNSS/INS Integrated Navigation with PPP",
                authors=["Alice", "Bob"],
                year=2024,
                venue="arXiv",
                url="https://arxiv.org/abs/2401.00001",
                citation_count=None,
                relevance_score=0.91,
                summary="A robust PPP-based fusion approach.",
            )
        ][:max_results]

    cache_set_called = False

    def _cache_set(_key: str, _value: dict):
        nonlocal cache_set_called
        cache_set_called = True

    monkeypatch.setattr(service.arxiv, "search", _ok_search)
    monkeypatch.setattr(service.cache, "set", _cache_set)

    payload = SearchRequest(
        query="GNSS PPP fusion positioning",
        mode=SearchMode.fast,
        domain="navigation",
        time_range="5y",
        source_types=[],
        history=[],
    )

    response = await service.search(payload)

    assert response.query_meta["warnings"] == []
    assert cache_set_called is True
