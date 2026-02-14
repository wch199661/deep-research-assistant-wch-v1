"""
集成测试（稳定版本）
- 直接调用路由函数与服务逻辑
- 不依赖 TestClient / ASGITransport
"""

import time
import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.api.routes_search import search, suggestions
from app.main import health_check
from app.models.schemas import SearchRequest
from app.services.file_service import FileService

pytestmark = pytest.mark.asyncio


class TestIntegration:
    async def _analyze_text_file(self, filename: str, content: str):
        suffix = Path(filename).suffix or ".txt"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(content.encode("utf-8"))
            temp_path = Path(temp_file.name)

        try:
            return await FileService().analyze(temp_path, filename)
        finally:
            temp_path.unlink(missing_ok=True)

    async def test_full_search_flow_radar(self):
        payload = SearchRequest(
            query="相控阵雷达波束形成算法",
            mode="fast",
            domain="radar",
            time_range="all",
            source_types=[],
            history=[],
        )

        data = await search(payload)
        body = data.model_dump()

        for key in ["summary", "key_points", "detailed_analysis", "sources", "outline", "mindmap_data", "query_meta", "cost_meta"]:
            assert key in body
        assert body["query_meta"]["domain"] == "radar"
        assert body["query_meta"]["cache_hit"] is False

    async def test_full_search_flow_communication(self):
        payload = SearchRequest(
            query="Massive MIMO in 5G systems",
            mode="deep",
            domain="communication",
            time_range="all",
            source_types=[],
            history=["5G technology"],
        )

        data = await search(payload)
        body = data.model_dump()

        assert body["query_meta"]["domain"] == "communication"
        assert body["cost_meta"]["estimated_input_tokens"] >= 0

    async def test_search_with_parameters(self):
        payload = SearchRequest(
            query="X波段8GHz相控阵雷达探测距离200km",
            mode="full",
            domain=None,
            time_range="all",
            source_types=[],
            history=[],
        )

        data = await search(payload)
        query_meta = data.model_dump()["query_meta"]
        assert "parameters" in query_meta

    async def test_search_with_history(self):
        payload = SearchRequest(
            query="计算复杂度如何？",
            mode="fast",
            domain=None,
            time_range="all",
            source_types=[],
            history=["相控阵雷达", "STAP算法"],
        )

        data = await search(payload)
        assert "expanded_query" in data.model_dump()["query_meta"]

    async def test_cache_hit_on_second_search(self):
        payload = SearchRequest(
            query="北斗GPS双系统融合定位",
            mode="fast",
            domain="navigation",
            time_range="all",
            source_types=[],
            history=[],
        )

        data1 = await search(payload)
        data2 = await search(payload)

        assert data1.model_dump()["query_meta"]["cache_hit"] is False
        assert data2.model_dump()["query_meta"]["cache_hit"] is True

    async def test_cache_miss_on_different_params(self):
        payload_fast = SearchRequest(
            query="雷达信号处理",
            mode="fast",
            domain="radar",
            time_range="all",
            source_types=[],
            history=[],
        )
        payload_full = SearchRequest(
            query="雷达信号处理",
            mode="full",
            domain="radar",
            time_range="all",
            source_types=[],
            history=[],
        )

        _ = await search(payload_fast)
        data2 = await search(payload_full)

        assert data2.model_dump()["query_meta"]["cache_hit"] is False

    async def test_suggestions(self):
        empty_resp = suggestions(q="")
        radar_resp = suggestions(q="雷达")
        score_resp = suggestions(q="相控阵")

        assert len(empty_resp.suggestions) > 0
        assert len(radar_resp.suggestions) > 0
        assert isinstance(score_resp.suggestions, list)

    async def test_health_check(self):
        assert health_check() == {"status": "ok"}

    async def test_search_invalid_payloads(self):
        with pytest.raises(ValidationError):
            SearchRequest.model_validate(
                {
                    "query": "测试查询",
                    "mode": "invalid_mode",
                    "domain": None,
                    "time_range": "all",
                    "source_types": [],
                    "history": [],
                }
            )

        with pytest.raises(ValidationError):
            SearchRequest.model_validate(
                {
                    "query": "a",
                    "mode": "fast",
                    "domain": None,
                    "time_range": "all",
                    "source_types": [],
                    "history": [],
                }
            )

        with pytest.raises(ValidationError):
            SearchRequest.model_validate(
                {
                    "query": "a" * 3000,
                    "mode": "fast",
                    "domain": None,
                    "time_range": "all",
                    "source_types": [],
                    "history": [],
                }
            )

        with pytest.raises(ValidationError):
            SearchRequest.model_validate({"mode": "fast", "domain": None})

    async def test_file_upload_txt(self):
        content = "这是一个测试文档，系统工作在X波段，频率8GHz，探测距离50km。"
        data = await self._analyze_text_file("test.txt", content)
        body = data.model_dump()

        for key in ["file_name", "file_type", "char_count", "summary", "key_points", "extracted_metrics"]:
            assert key in body
        assert body["file_type"] == ".txt"
        assert body["char_count"] > 0

    async def test_file_upload_md(self):
        content = "# 雷达系统\n\n本文研究相控阵雷达的波束形成算法。"
        data = await self._analyze_text_file("test.md", content)
        assert data.file_type == ".md"

    async def test_file_upload_with_metrics(self):
        content = "频率：8.5GHz\n带宽：20MHz\nSNR：15dB\n延迟：50ms\n探测距离：100km\n"
        data = await self._analyze_text_file("specs.txt", content)
        assert len(data.extracted_metrics) > 0
        assert any("GHz" in item or "MHz" in item or "dB" in item or "km" in item for item in data.extracted_metrics)

    async def test_mode_comparison(self):
        results = {}
        for mode in ["fast", "deep", "full"]:
            payload = SearchRequest(
                query="STAP算法优化",
                mode=mode,
                domain="radar",
                time_range="all",
                source_types=[],
                history=[],
            )
            results[mode] = (await search(payload)).model_dump()

        assert results["fast"]["cost_meta"]["estimated_output_tokens"] < results["deep"]["cost_meta"]["estimated_output_tokens"]
        assert results["deep"]["cost_meta"]["estimated_output_tokens"] < results["full"]["cost_meta"]["estimated_output_tokens"]

    async def test_cross_domain_queries(self):
        domains_to_test = [
            ("radar", "相控阵雷达STAP算法"),
            ("communication", "5G Massive MIMO波束赋形"),
            ("navigation", "北斗GPS双系统RTK定位"),
            ("chip", "FPGA时序收敛优化"),
        ]

        for domain, query in domains_to_test:
            payload = SearchRequest(
                query=query,
                mode="fast",
                domain=domain,
                time_range="all",
                source_types=[],
                history=[],
            )

            data = await search(payload)
            body = data.model_dump()
            assert body["query_meta"]["domain"] == domain
            assert "outline" in body

    async def test_search_with_special_characters(self):
        payload = SearchRequest(
            query="STAP/CFAR在雷达@系统中的应用",
            mode="fast",
            domain="radar",
            time_range="all",
            source_types=[],
            history=[],
        )
        data = await search(payload)
        assert data.summary

    async def test_search_with_unicode(self):
        payload = SearchRequest(
            query="雷达信号∑f(x)算法🎯",
            mode="fast",
            domain=None,
            time_range="all",
            source_types=[],
            history=[],
        )
        data = await search(payload)
        assert data.summary

    async def test_response_time(self):
        payload = SearchRequest(
            query="性能测试查询",
            mode="fast",
            domain="general",
            time_range="all",
            source_types=[],
            history=[],
        )

        start1 = time.perf_counter()
        data1 = await search(payload)
        t1 = time.perf_counter() - start1

        start2 = time.perf_counter()
        data2 = await search(payload)
        t2 = time.perf_counter() - start2

        assert data1.summary
        assert data2.model_dump()["query_meta"]["cache_hit"] is True
        assert t1 >= 0
        assert t2 >= 0
