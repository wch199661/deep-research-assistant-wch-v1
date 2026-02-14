import logging

from fastapi import APIRouter, HTTPException, Query

from app.data.domain_knowledge import SUGGESTION_SEEDS
from app.models.schemas import SearchRequest, SearchResponse, SuggestionResponse
from app.services.search_service import SearchService

logger = logging.getLogger(__name__)

router = APIRouter()
search_service = SearchService()


@router.post("/search", response_model=SearchResponse)
async def search(payload: SearchRequest) -> SearchResponse:
    try:
        return await search_service.search(payload)
    except Exception as exc:
        logger.exception("Search endpoint failed")
        raise HTTPException(status_code=500, detail=f"搜索失败: {exc}") from exc


@router.get("/suggestions", response_model=SuggestionResponse)
def suggestions(q: str = Query(default="", max_length=120)) -> SuggestionResponse:
    q_lower = q.strip().lower()
    if not q_lower:
        return SuggestionResponse(suggestions=SUGGESTION_SEEDS[:5])

    scored: list[tuple[int, str]] = []
    for suggestion in SUGGESTION_SEEDS:
        score = 0
        if q_lower in suggestion.lower():
            score += 2
        for token in q_lower.split():
            if token and token in suggestion.lower():
                score += 1
        if score > 0:
            scored.append((score, suggestion))

    ranked = [item for _, item in sorted(scored, key=lambda x: x[0], reverse=True)]
    if not ranked:
        ranked = SUGGESTION_SEEDS[:5]
    return SuggestionResponse(suggestions=ranked[:6])
