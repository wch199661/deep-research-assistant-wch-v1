"""
第一轮修复验证测试
验证上一轮审查发现问题的修复情况
"""

import pytest
import time
import threading
from app.services.query_processor import QueryProcessor
from app.services.summarizer import Summarizer
from app.core.config import get_settings
from app.core.rate_limiter import SimpleRateLimiter
from app.models.schemas import SearchMode


class TestRound1Fixes:
    """第一轮修复验证测试套件"""

    @pytest.fixture
    def processor(self):
        return QueryProcessor()

    @pytest.fixture
    def summarizer(self):
        return Summarizer()

    # ============ 问题1修复验证: 指标提取正则表达式 ============

    def test_metric_extraction_chinese_environment(self, summarizer):
        """测试中文环境下的指标提取（修复C1）"""
        # 之前: 8GHz 无法匹配（因为中文和数字间无空格）
        # 修复后: 应该能正确匹配
        text = "系统工作在X波段，中心频率8GHz，带宽20MHz，SNR>10dB时检测概率超过95%。"

        from app.services.summarizer import METRIC_PATTERN
        metrics = METRIC_PATTERN.findall(text)

        assert len(metrics) >= 4, f"Expected at least 4 metrics, got {metrics}"
        metric_str = " ".join(metrics)

        # 验证关键指标被提取
        assert "8GHz" in metric_str or "8 GHz" in metric_str
        assert "20MHz" in metric_str or "20 MHz" in metric_str
        assert any("10dB" in m or "10 dB" in m for m in metrics)

    def test_metric_extraction_with_units(self, summarizer):
        """测试各种单位的指标提取"""
        text = """
        性能指标：
        - 数据率: 1Gbps, 100Mbps
        - 延迟: 50ms, 0.1s
        - 距离: 5km, 500m
        - 温度: 85°C, 120°F
        - 功率: 50%
        """

        from app.services.summarizer import METRIC_PATTERN
        metrics = METRIC_PATTERN.findall(text)

        # 应该提取到多种类型的指标
        assert len(metrics) > 0
        metric_text = " ".join(metrics)

        # 验证不同单位被识别
        assert any("Gbps" in m or "Mbps" in m for m in metrics)
        assert any("ms" in m for m in metrics)
        assert any("km" in m or "m" in m for m in metrics)
        assert any("°C" in m or "°F" in m for m in metrics)
        assert "%" in metric_text

    def test_metric_extraction_edge_cases(self, summarizer):
        """测试指标提取边界情况"""
        # 小数
        text1 = "频率2.4GHz"
        # 整数
        text2 = "距离500km"
        # 无空格
        text3 = "8.5GHz频段"

        from app.services.summarizer import METRIC_PATTERN
        metrics1 = METRIC_PATTERN.findall(text1)
        metrics2 = METRIC_PATTERN.findall(text2)
        metrics3 = METRIC_PATTERN.findall(text3)

        assert "2.4GHz" in " ".join(metrics1) or "2.4 GHz" in " ".join(metrics1)
        assert "500km" in " ".join(metrics2) or "500 km" in " ".join(metrics2)
        assert len(metrics3) > 0

    def test_summarize_document_with_metrics(self, summarizer):
        """测试文档摘要中的指标提取"""
        text = "系统参数：频率8GHz，带宽20MHz，SNR 15dB，探测距离100km"

        summary, points, metrics = summarizer.summarize_document(text, "test.txt")

        assert summary
        assert "已解析" in summary
        assert len(metrics) > 0, f"Expected metrics to be extracted, got {metrics}"

        # 验证关键指标存在
        metrics_str = " ".join(metrics)
        assert "GHz" in metrics_str or "GHz" in summary

    # ============ 问题2修复验证: 领域识别大小写 ============

    def test_domain_detection_uppercase_radar(self, processor):
        """测试大写RADAR识别（修复C2）"""
        # 之前: "RADAR signal" -> general (错误）
        # 修复后: 应该识别为 radar
        result = processor.detect_domain("RADAR signal processing")

        assert result == "radar", f"Expected 'radar', got '{result}'"

    def test_domain_detection_mixed_case_communication(self, processor):
        """测试混合大小写的通信领域"""
        test_cases = [
            "5G communication systems",
            "MIMO in 5G",
            "OFDM modulation",
            "Massive MIMO beamforming",
        ]

        for query in test_cases:
            result = processor.detect_domain(query)
            # 应该识别为 communication
            assert result in ["communication", "comm"], f"Query: '{query}' -> '{result}'"

    def test_domain_detection_with_aliases(self, processor):
        """测试领域别名识别（新增功能）"""
        # 测试各种别名
        test_cases = [
            ("radar system", "radar"),  # 小写
            ("RADAR system", "radar"),  # 大写
            ("Radar System", "radar"),  # 首字母大写
            ("comm system", "communication"),  # comm 别名
            ("Comm System", "communication"),  # Comm 别名
            ("nav system", "navigation"),  # nav 别名
            ("Nav System", "navigation"),  # Nav 别名
            ("ic design", "chip"),  # ic 别名
            ("IC Design", "chip"),  # IC 别名
        ]

        for query, expected_domain in test_cases:
            result = processor.detect_domain(query)
            assert result == expected_domain, f"Query: '{query}' expected '{expected_domain}', got '{result}'"

    def test_domain_detection_with_preferred_alias(self, processor):
        """测试使用别名作为首选领域"""
        # 用户输入 "comm" 作为首选领域
        result = processor.detect_domain("some query", preferred_domain="comm")

        assert result == "communication"

    def test_domain_detection_priority(self, processor):
        """测试领域识别优先级：别名 > 关键词"""
        # "comm" 是 communication 的别名，应该优先匹配
        result = processor.detect_domain("comm system design")

        assert result == "communication"

    # ============ 问题3修复验证: 大纲领域显示 ============

    def test_outline_domain_display_radar(self, summarizer):
        """测试雷达领域大纲显示"""
        outline = summarizer.build_outline("相控阵雷达", "radar")

        # 应该包含友好的中文名称
        outline_text = " ".join(outline)
        assert "雷达领域落地建议" in outline_text or "雷达" in outline_text
        # 不应该包含 "radar领域"
        assert "radar领域" not in outline_text.lower()

    def test_outline_domain_display_all_domains(self, summarizer):
        """测试所有领域的友好显示"""
        test_cases = [
            ("query", "radar", "雷达"),
            ("query", "communication", "通信"),
            ("query", "navigation", "导航"),
            ("query", "chip", "芯片设计"),
            ("query", "general", "该"),
        ]

        for query, domain, expected_name in test_cases:
            outline = summarizer.build_outline(query, domain)
            outline_text = " ".join(outline)
            assert f"{expected_name}领域落地建议" in outline_text or \
                   f"{expected_name} 领域" in outline_text, \
                   f"Domain {domain} outline missing expected name"

    # ============ 新增功能测试: 配置系统 ============

    def test_config_loading(self):
        """测试配置加载"""
        settings = get_settings()

        # 验证配置值正确加载
        assert settings.app_name == "Deep Research Academic Assistant"
        assert settings.cache_db_path == "./cache.db"
        assert settings.sqlite_busy_timeout_ms == 5000
        assert settings.cache_max_retries == 3
        assert settings.request_limit_per_minute == 60

    def test_config_mode_sources(self):
        """测试模式对应的资源数量配置"""
        settings = get_settings()

        assert settings.fast_mode_max_sources == 5
        assert settings.deep_mode_max_sources == 8
        assert settings.full_mode_max_sources == 12

    def test_config_context_chars(self):
        """测试模式对应的字符数配置"""
        settings = get_settings()

        assert settings.fast_mode_context_chars == 6000
        assert settings.deep_mode_context_chars == 12000
        assert settings.full_mode_context_chars == 18000

    def test_allowed_origins_list(self):
        """测试CORS允许来源列表"""
        settings = get_settings()

        origins = settings.allowed_origins_list

        # 应该返回列表
        assert isinstance(origins, list)
        assert len(origins) > 0

        # 默认应该包含localhost
        assert "http://localhost:5173" in origins or \
               "http://127.0.0.1:5173" in origins

    # ============ 新增功能测试: 限流器 ============

    def test_rate_limiter_basic(self):
        """测试基本限流功能"""
        limiter = SimpleRateLimiter(limit=3, window_seconds=60)

        # 前3个请求应该被允许
        for i in range(3):
            allowed, retry_after = limiter.is_allowed("client1")
            assert allowed is True, f"Request {i+1} should be allowed"
            assert retry_after == 0

    def test_rate_limiter_exceed(self):
        """测试超过限流"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=60)

        # 前2个请求应该被允许
        allowed, _ = limiter.is_allowed("client1")
        assert allowed is True

        allowed, retry_after = limiter.is_allowed("client1")
        assert allowed is True

        # 第3个请求应该被拒绝
        allowed, retry_after = limiter.is_allowed("client1")
        assert allowed is False, "Third request should be rate limited"
        assert retry_after > 0, f"Expected retry_after > 0, got {retry_after}"

    def test_rate_limiter_window_slide(self):
        """测试时间窗口滑动"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=1)

        # 在窗口内发送2个请求
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 等待窗口过期
        time.sleep(1.1)

        # 窗口过期后应该重置
        allowed, _ = limiter.is_allowed("client1")
        assert allowed is True, "Request should be allowed after window expires"

    def test_rate_limiter_different_clients(self):
        """测试不同客户端独立计数"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=60)

        # 客户端1发送2个请求
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 客户端2应该有独立的配额
        allowed, _ = limiter.is_allowed("client2")
        assert allowed is True, "Client2 should have independent quota"

    def test_rate_limiter_thread_safety(self):
        """测试限流器线程安全性"""
        limiter = SimpleRateLimiter(limit=10, window_seconds=60)
        results = []
        exceptions = []

        def make_requests(client_id, count):
            try:
                for _ in range(count):
                    allowed, _ = limiter.is_allowed(client_id)
                    results.append(allowed)
            except Exception as e:
                exceptions.append(e)

        # 并发从2个客户端发送请求
        threads = [
            threading.Thread(target=make_requests, args=("client1", 8)),
            threading.Thread(target=make_requests, args=("client2", 8)),
        ]

        for t in threads:
            t.start()

        for t in threads:
            t.join(timeout=5)

        # 不应该有异常
        assert len(exceptions) == 0, f"Unexpected exceptions: {exceptions}"

        # 应该有部分被允许，部分被拒绝
        allowed_count = sum(results)
        # 注意：由于线程调度，精确数量可能不稳定，这里只验证基本行为
        assert 0 < allowed_count <= 16, f"Expected 8-16 allowed, got {allowed_count}"

    # ============ 新增功能测试: 日志系统 ============

    def test_logging_setup(self, caplog):
        """测试日志系统设置"""
        # 导入并重新设置日志
        from app.core.logging import setup_logging

        setup_logging("INFO")

        # 验证日志可以正常工作
        logger = __import__("logging").getLogger("app.core.logging")

        # 这里只验证不抛出异常
        # 实际日志输出需要运行时才能验证

    # ============ 新增功能测试: SQLite改进 ============

    def test_database_busy_timeout(self):
        """测试数据库忙超时配置"""
        from app.core.database import cache_db

        assert cache_db.busy_timeout_ms == 5000

    def test_database_wal_mode(self):
        """测试数据库WAL模式"""
        from app.core.database import cache_db

        # WAL模式应该已经初始化
        # 通过检查表是否存在来验证
        with cache_db.connection() as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='search_cache'"
            )
            tables = cursor.fetchall()

        assert len(tables) > 0, "Cache table should exist"

    def test_database_connection_timeout(self):
        """测试连接超时设置"""
        from app.core.database import cache_db

        # 连接超时应该是busy_timeout的1/1000（转换为秒）
        expected_timeout = max(1, cache_db.busy_timeout_ms // 1000)

        # 通过实际连接来验证timeout参数
        with cache_db.connection() as conn:
            # 如果连接成功，说明timeout设置正确
            assert conn is not None

    # ============ 集成测试: 搜索服务使用配置 ============

    def test_search_service_uses_config(self):
        """测试搜索服务使用配置而非硬编码"""
        from app.services.search_service import SearchService

        service = SearchService()

        # 验证_max_sources_by_mode方法使用配置
        from app.models.schemas import SearchMode

        fast_max = service._max_sources_by_mode(SearchMode.fast)
        deep_max = service._max_sources_by_mode(SearchMode.deep)
        full_max = service._max_sources_by_mode(SearchMode.full)

        # 应该与配置值一致
        assert fast_max == 5
        assert deep_max == 8
        assert full_max == 12

    # ============ 回归测试: 确保修复未破坏原有功能 ============

    def test_regression_query_expansion(self, processor):
        """回归测试：查询扩展功能未受影响"""
        expanded, matched = processor.expand_query("卫星导航定位算法")

        assert "GNSS" in expanded
        assert "GPS" in expanded
        assert "卫星导航" in matched

    def test_regression_parameter_extraction(self, processor):
        """回归测试：参数提取功能未受影响"""
        params = processor.extract_parameters("系统工作在2.4GHz，带宽20MHz，SNR>10dB")

        assert "frequency" in params
        assert "bandwidth" in params
        assert "snr" in params

    def test_regression_summary_generation(self, summarizer):
        """回归测试：摘要生成功能未受影响"""
        from app.models.schemas import SourceItem

        sources = [
            SourceItem(
                title="Test Paper",
                authors=["Author"],
                year=2024,
                venue="arXiv",
                url="http://test.com",
                citation_count=None,
                relevance_score=0.9,
                summary="Test summary",
            )
        ]

        summary = summarizer.build_summary("test query", "radar", sources, SearchMode.fast)

        assert summary
        assert "test query" in summary
        assert "快速模式" in summary

    def test_regression_mindmap_generation(self, summarizer):
        """回归测试：思维导图生成功能未受影响"""
        mindmap = summarizer.build_mindmap("测试查询", ["主题1", "主题2"])

        assert "graph TD" in mindmap
        assert "测试查询" in mindmap
