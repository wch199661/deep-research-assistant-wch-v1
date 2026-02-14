import pytest

from app.api import routes_search
from app.core.database import cache_db
from app.main import rate_limiter
from app.models.schemas import SourceItem


@pytest.fixture
def mock_sources() -> list[SourceItem]:
    return [
        SourceItem(
            title="Adaptive Beamforming for Phased Array Radar",
            authors=["Alice", "Bob"],
            year=2024,
            venue="arXiv",
            url="https://arxiv.org/abs/2401.00001",
            citation_count=None,
            relevance_score=0.95,
            summary="Proposes a robust beamforming method with low complexity.",
        ),
        SourceItem(
            title="STAP Optimization in Airborne Radar",
            authors=["Carol"],
            year=2023,
            venue="arXiv",
            url="https://arxiv.org/abs/2312.00002",
            citation_count=None,
            relevance_score=0.9,
            summary="Improves clutter suppression and runtime efficiency.",
        ),
    ]


@pytest.fixture(autouse=True)
def reset_runtime_state() -> None:
    rate_limiter._history.clear()
    with cache_db.connection() as conn:
        conn.execute("DELETE FROM search_cache")
        conn.commit()


@pytest.fixture(autouse=True)
def patch_arxiv_search(monkeypatch: pytest.MonkeyPatch, mock_sources: list[SourceItem]) -> None:
    async def _mock_search(*, query: str, max_results: int = 8) -> list[SourceItem]:
        return mock_sources[:max_results]

    monkeypatch.setattr(routes_search.search_service.arxiv, "search", _mock_search)
