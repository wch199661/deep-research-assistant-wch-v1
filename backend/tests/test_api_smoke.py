import pytest

from app.api.routes_search import search, suggestions
from app.main import health_check
from app.models.schemas import SearchRequest

pytestmark = pytest.mark.asyncio


async def test_health() -> None:
    assert health_check() == {"status": "ok"}


async def test_suggestions() -> None:
    resp = suggestions(q='雷达')
    assert isinstance(resp.suggestions, list)


async def test_search_contract() -> None:
    payload = SearchRequest(
        query='相控阵雷达波束形成算法',
        mode='fast',
        domain='radar',
        time_range='all',
        source_types=[],
        history=[],
    )

    body = await search(payload)

    for key in [
        'summary',
        'key_points',
        'detailed_analysis',
        'sources',
        'outline',
        'mindmap_data',
        'query_meta',
        'cost_meta',
    ]:
        assert key in body.model_dump()
