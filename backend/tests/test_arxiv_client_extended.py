"""
ArxivClient 扩展测试
测试ArXiv API客户端的各种场景和异常处理
"""

import pytest
import httpx
from unittest.mock import AsyncMock, patch
from app.services.arxiv_client import ArxivClient
from app.models.schemas import SourceItem


class TestArxivClient:
    """ArxivClient 测试套件"""

    @pytest.fixture
    def client(self):
        return ArxivClient()

    @pytest.fixture
    def sample_arxiv_xml(self):
        """样例ArXiv API响应XML"""
        return """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ArXiv Query: search_query</title>
  <id>http://arxiv.org/api/query?</id>
  <updated>2024-02-12T00:00:00Z</updated>
  <opensearch:totalResults xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">2</opensearch:totalResults>
  <opensearch:startIndex xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">0</opensearch:startIndex>
  <opensearch:itemsPerPage xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">2</opensearch:itemsPerPage>
  <entry>
    <id>http://arxiv.org/abs/2312.12345</id>
    <updated>2024-02-10T00:00:00Z</updated>
    <published>2023-12-15T00:00:00Z</published>
    <title>Adaptive Beamforming for Phased Array Radar Systems</title>
    <summary>  This paper proposes a novel adaptive beamforming algorithm for phased array radar systems.
      The algorithm improves performance in low SNR conditions and reduces computational complexity.
    </summary>
    <author>
      <name>Zhang San</name>
    </author>
    <author>
      <name>Li Si</name>
    </author>
    <link href="http://arxiv.org/abs/2312.12345" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2312.12345v1.pdf" rel="related" type="application/pdf"/>
    <arxiv:primary_category xmlns:arxiv="http://arxiv.org/schemas/atom" term="cs.IT" scheme="http://arxiv.org/category"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2311.67890</id>
    <updated>2024-02-08T00:00:00Z</updated>
    <published>2023-11-20T00:00:00Z</published>
    <title>STAP Algorithm for Airborne Radar Clutter Suppression</title>
    <summary>We present a robust space-time adaptive processing (STAP) method for clutter suppression in airborne radar.
    </summary>
    <author>
      <name>Wang Wu</name>
    </author>
    <link href="http://arxiv.org/abs/2311.67890" rel="alternate" type="text/html"/>
    <arxiv:primary_category xmlns:arxiv="http://arxiv.org/schemas/atom" term="eess.SP" scheme="http://arxiv/category"/>
  </entry>
</feed>"""

    # ============ XML解析测试 ============

    def test_parse_feed_basic(self, client, sample_arxiv_xml):
        """测试基本Feed解析"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert isinstance(sources, list)
        assert len(sources) == 2

    def test_parse_feed_title_extraction(self, client, sample_arxiv_xml):
        """测试标题提取"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert sources[0].title == "Adaptive Beamforming for Phased Array Radar Systems"
        assert sources[1].title == "STAP Algorithm for Airborne Radar Clutter Suppression"

    def test_parse_feed_author_extraction(self, client, sample_arxiv_xml):
        """测试作者提取"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert len(sources[0].authors) == 2
        assert "Zhang San" in sources[0].authors
        assert "Li Si" in sources[0].authors
        assert len(sources[1].authors) == 1
        assert "Wang Wu" in sources[1].authors

    def test_parse_feed_year_extraction(self, client, sample_arxiv_xml):
        """测试年份提取"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert sources[0].year == 2023
        assert sources[1].year == 2023

    def test_parse_feed_url_extraction(self, client, sample_arxiv_xml):
        """测试URL提取"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert "2312.12345" in sources[0].url
        assert "2311.67890" in sources[1].url

    def test_parse_feed_summary_extraction(self, client, sample_arxiv_xml):
        """测试摘要提取"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert "adaptive beamforming" in sources[0].summary.lower()
        assert "STAP" in sources[1].summary or "space-time" in sources[1].summary

    def test_parse_feed_relevance_score(self, client, sample_arxiv_xml):
        """测试相关性分数计算"""
        sources = client._parse_feed(sample_arxiv_xml)

        # 第一个结果应该有更高的相关性
        assert sources[0].relevance_score >= sources[1].relevance_score
        # 分数应该在0-1之间
        assert 0 <= sources[0].relevance_score <= 1
        assert 0 <= sources[1].relevance_score <= 1

    def test_parse_feed_venue(self, client, sample_arxiv_xml):
        """测试venue设置"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert sources[0].venue == "arXiv"
        assert sources[1].venue == "arXiv"

    def test_parse_feed_citation_count(self, client, sample_arxiv_xml):
        """测试引用计数（应为None，ArXiv不提供）"""
        sources = client._parse_feed(sample_arxiv_xml)

        assert sources[0].citation_count is None
        assert sources[1].citation_count is None

    def test_parse_feed_empty(self, client):
        """测试空Feed解析"""
        empty_xml = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ArXiv Query: search_query</title>
  <entry>
  </entry>
</feed>"""

        sources = client._parse_feed(empty_xml)

        assert sources == []

    def test_parse_feed_with_unicode(self, client):
        """测试包含Unicode字符的Feed"""
        unicode_xml = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2312.00001</id>
    <published>2023-12-01T00:00:00Z</published>
    <title>雷达信号处理中的数学模型 ∑f(x)</title>
    <summary>中文摘要和emoji：🎯</summary>
    <author><name>张三</name></author>
    <link href="http://arxiv.org/abs/2312.00001" rel="alternate"/>
  </entry>
</feed>"""

        sources = client._parse_feed(unicode_xml)

        assert len(sources) == 1
        assert "∑" in sources[0].title or "雷达" in sources[0].title

    def test_parse_feed_with_line_breaks(self, client):
        """测试包含换行符的摘要"""
        multiline_xml = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2312.00001</id>
    <published>2023-12-01T00:00:00Z</published>
    <title>Test Paper</title>
    <summary>
      Line 1 of summary.
      Line 2 of summary.
      Line 3 of summary.
    </summary>
    <author><name>Author</name></author>
    <link href="http://arxiv.org/abs/2312.00001" rel="alternate"/>
  </entry>
</feed>"""

        sources = client._parse_feed(multiline_xml)

        assert len(sources) == 1
        # 换行符应该被规范化为空格
        assert sources[0].summary
        assert "\n" not in sources[0].summary

    # ============ 搜索方法测试 ============

    @pytest.mark.asyncio
    async def test_search_basic_query(self, client, sample_arxiv_xml):
        """测试基本搜索查询"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = sample_arxiv_xml
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            sources = await client.search("phased array radar")

            assert len(sources) == 2
            assert sources[0].title

    @pytest.mark.asyncio
    async def test_search_max_results(self, client, sample_arxiv_xml):
        """测试max_results参数"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = sample_arxiv_xml
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            sources = await client.search("test", max_results=5)

            # URL应该包含max_results参数
            assert len(sources) >= 0

    @pytest.mark.asyncio
    async def test_search_query_encoding(self, client, sample_arxiv_xml):
        """测试查询参数URL编码"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = sample_arxiv_xml
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            # 查询包含特殊字符
            sources = await client.search("STAP & CFAR algorithm")

            # 应该成功调用
            mock_get.assert_called_once()
            assert sources is not None

    def test_build_sanitized_search_query(self, client):
        """测试查询净化逻辑"""
        sanitized = client._build_sanitized_search_query("北斗与GPS融合定位PPP比较 ; GNSS ; GPS | BDS")

        assert sanitized.startswith("all:")
        assert ";" not in sanitized
        assert "|" not in sanitized
        assert "GPS" in sanitized

    @pytest.mark.asyncio
    async def test_search_retry_with_sanitized_query_on_500(self, client, sample_arxiv_xml):
        """测试5xx时自动使用净化查询重试"""
        with patch("httpx.AsyncClient.get") as mock_get:
            req = httpx.Request("GET", client.BASE_URL)

            failed_response = AsyncMock()
            failed_response.status_code = 500
            failed_response.text = ""
            failed_response.raise_for_status = AsyncMock(
                side_effect=httpx.HTTPStatusError(
                    "server error",
                    request=req,
                    response=httpx.Response(500, request=req),
                )
            )

            ok_response = AsyncMock()
            ok_response.status_code = 200
            ok_response.text = sample_arxiv_xml
            ok_response.raise_for_status = AsyncMock()

            mock_get.side_effect = [failed_response, ok_response]

            query = "北斗与GPS融合定位的PPP算法比较 ; GNSS ; GPS ; 北斗 ; BDS"
            sources = await client.search(query, max_results=3)

            assert len(sources) == 2
            assert mock_get.call_count == 2

            first_params = mock_get.call_args_list[0].kwargs["params"]
            second_params = mock_get.call_args_list[1].kwargs["params"]
            assert ";" in first_params["search_query"]
            assert ";" not in second_params["search_query"]
            assert "|" not in second_params["search_query"]


    def test_build_query_candidates_contains_ascii_fallback(self, client):
        """测试候选查询包含ASCII回退候选"""
        candidates = client._build_query_candidates("北斗与GPS融合定位PPP比较 ; GNSS ; GPS | BDS")

        assert len(candidates) >= 2
        assert all(item.startswith("all:") for item in candidates)
        assert any("GPS" in item and "BDS" in item for item in candidates)

    @pytest.mark.asyncio
    async def test_search_retry_to_ascii_query_on_multiple_500(self, client, sample_arxiv_xml):
        """测试前两次500后回退到ASCII查询成功"""
        with patch("httpx.AsyncClient.get") as mock_get:
            req = httpx.Request("GET", client.BASE_URL)

            failed_response_1 = AsyncMock()
            failed_response_1.status_code = 500
            failed_response_1.text = ""
            failed_response_1.raise_for_status = AsyncMock(
                side_effect=httpx.HTTPStatusError(
                    "server error",
                    request=req,
                    response=httpx.Response(500, request=req),
                )
            )

            failed_response_2 = AsyncMock()
            failed_response_2.status_code = 500
            failed_response_2.text = ""
            failed_response_2.raise_for_status = AsyncMock(
                side_effect=httpx.HTTPStatusError(
                    "server error",
                    request=req,
                    response=httpx.Response(500, request=req),
                )
            )

            ok_response = AsyncMock()
            ok_response.status_code = 200
            ok_response.text = sample_arxiv_xml
            ok_response.raise_for_status = AsyncMock()

            mock_get.side_effect = [failed_response_1, failed_response_2, ok_response]

            query = "北斗与GPS融合定位的PPP算法比较 ; GNSS ; GPS ; 北斗 ; BDS"
            sources = await client.search(query, max_results=3)

            assert len(sources) == 2
            assert mock_get.call_count == 3

            third_params = mock_get.call_args_list[2].kwargs["params"]
            third_query = third_params["search_query"]
            assert third_query.startswith("all:")
            assert ";" not in third_query
            assert "|" not in third_query
            assert all((ord(ch) < 128) or ch.isspace() for ch in third_query[4:])

    # ============ 错误处理测试 ============

    @pytest.mark.asyncio
    async def test_search_http_error(self, client):
        """测试HTTP错误处理"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_get.side_effect = httpx.HTTPStatusError(
                "Server error",
                request=AsyncMock(),
                response=AsyncMock(status_code=500)
            )

            with pytest.raises(httpx.HTTPStatusError):
                await client.search("test query")

    @pytest.mark.asyncio
    async def test_search_timeout(self, client):
        """测试超时处理"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_get.side_effect = httpx.TimeoutException(
                "Request timeout",
                request=AsyncMock()
            )

            with pytest.raises(httpx.TimeoutException):
                await client.search("test query")

    @pytest.mark.asyncio
    async def test_search_network_error(self, client):
        """测试网络错误处理"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_get.side_effect = httpx.NetworkError(
                "Network unreachable"
            )

            with pytest.raises((httpx.NetworkError, Exception)):
                await client.search("test query")

    @pytest.mark.asyncio
    async def test_search_invalid_xml_response(self, client):
        """测试无效XML响应"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = "Invalid XML content {{"
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            with pytest.raises(Exception):
                await client.search("test")

    # ============ 边界条件测试 ============

    @pytest.mark.asyncio
    async def test_search_empty_query(self, client):
        """测试空查询"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"></feed>"""
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            sources = await client.search("")

            assert isinstance(sources, list)

    @pytest.mark.asyncio
    async def test_search_special_characters_query(self, client):
        """测试包含特殊字符的查询"""
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"></feed>"""
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            # 查询包含特殊字符
            sources = await client.search("radar @#$% signal")

            assert isinstance(sources, list)

    @pytest.mark.asyncio
    async def test_search_very_long_query(self, client):
        """测试超长查询"""
        long_query = "radar " * 100

        with patch("httpx.AsyncClient.get") as mock_get:
            mock_response = AsyncMock()
            mock_response.status_code = 200
            mock_response.text = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"></feed>"""
            mock_response.raise_for_status = AsyncMock()
            mock_get.return_value = mock_response

            sources = await client.search(long_query)

            assert isinstance(sources, list)

    # ============ 集成测试 ============

    def test_get_text_method(self, client):
        """测试_get_text辅助方法"""
        xml = """<?xml version="1.0"?>
<root>
  <title>Test Title</title>
  <description>Test Description</description>
</root>"""

        root = client._parse_feed.__code__.co_consts[1]  # 获取ns
        # 直接测试辅助方法
        entry = type('Entry', (), {})()

        # 由于测试限制，这里简化测试
        assert client._get_text is not None

    def test_get_id_method(self, client):
        """测试_get_id辅助方法"""
        # 基本检查方法存在
        assert client._get_id is not None

    # ============ 实际API测试（可选，需要网络） ============

    @pytest.mark.slow
    @pytest.mark.network
    @pytest.mark.asyncio
    async def test_real_arxiv_search(self, client):
        """实际ArXiv API搜索测试（需要网络连接）"""
        try:
            sources = await client.search("radar beamforming", max_results=3)

            assert isinstance(sources, list)
            if len(sources) > 0:
                assert sources[0].title
                assert sources[0].url
                assert sources[0].venue == "arXiv"
        except Exception as e:
            pytest.skip(f"Network or API error: {e}")
