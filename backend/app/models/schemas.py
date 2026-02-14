from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SearchMode(str, Enum):
    fast = "fast"
    deep = "deep"
    full = "full"


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    mode: SearchMode = SearchMode.full
    domain: str | None = None
    time_range: str = "all"
    source_types: list[str] = Field(default_factory=list)
    history: list[str] = Field(default_factory=list)


class SourceItem(BaseModel):
    title: str
    authors: list[str]
    year: int | None = None
    venue: str = "arXiv"
    url: str
    citation_count: int | None = None
    relevance_score: float
    summary: str


class StructuredAnalysis(BaseModel):
    background: str
    methodology: str
    results: str
    conclusions: str


class SearchResponse(BaseModel):
    summary: str
    key_points: list[str]
    detailed_analysis: StructuredAnalysis
    sources: list[SourceItem]
    related_topics: list[str]
    follow_up_questions: list[str]
    outline: list[str]
    mindmap_data: str
    query_meta: dict[str, Any]
    cost_meta: dict[str, Any]


class SuggestionResponse(BaseModel):
    suggestions: list[str]


class FileAnalyzeResponse(BaseModel):
    file_name: str
    file_type: str
    char_count: int
    summary: str
    key_points: list[str]
    extracted_metrics: list[str]
    warnings: list[str] = Field(default_factory=list)
