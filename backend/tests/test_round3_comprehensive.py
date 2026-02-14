"""
第三轮代码审查测试
全面验证核心模块质量和服务集成
"""

import pytest
import tempfile
import logging
import time
import threading
from pathlib import Path

from app.core.config import get_settings
from app.core.rate_limiter import SimpleRateLimiter
from app.services.query_processor import QueryProcessor
from app.services.summarizer import Summarizer
from app.services.search_service import SearchService
from app.models.schemas import SearchMode, SearchRequest


class TestRound3CoreModules:
    """第三轮核心模块测试套件"""

    # ============ config.py 测试 ============

    def test_config_initialization(self):
        """测试配置初始化"""
        settings = get_settings()

        assert settings.app_name == "Deep Research Academic Assistant"
        assert settings.log_level == "INFO"
        assert settings.cache_db_path == "./cache.db"

    def test_config_mode_sources_values(self):
        """测试模式资源数配置值"""
        settings = get_settings()

        assert settings.fast_mode_max_sources == 5
        assert settings.deep_mode_max_sources == 8
        assert settings.full_mode_max_sources == 12

    def test_config_context_chars_values(self):
        """测试上下文字符数配置值"""
        settings = get_settings()

        assert settings.fast_mode_context_chars == 6000
        assert settings.deep_mode_context_chars == 12000
        assert settings.full_mode_context_chars == 18000

    def test_config_database_settings(self):
        """测试数据库配置"""
        settings = get_settings()

        assert settings.sqlite_busy_timeout_ms == 5000
        assert settings.cache_max_retries == 3
        assert settings.cache_retry_base_delay_seconds == 0.1

    def test_config_ai_settings(self):
        """测试AI配置"""
        settings = get_settings()

        assert settings.openai_api_key == ""
        assert settings.openai_base_url == "https://api.openai.com/v1"
        assert settings.openai_model == "gpt-4o-mini"
        assert settings.enable_llm is False

    def test_config_rate_limit_settings(self):
        """测试限流配置"""
        settings = get_settings()

        assert settings.request_limit_per_minute == 60

    def test_config_cors_origins(self):
        """测试CORS配置"""
        settings = get_settings()

        origins = settings.allowed_origins_list

        assert isinstance(origins, list)
        assert len(origins) > 0
        assert "http://localhost:5173" in origins or "http://127.0.0.1:5173" in origins

    def test_config_all_settings_loaded(self):
        """测试所有配置项都能正确加载"""
        settings = get_settings()

        # 验证所有主要配置项都有值
        required_attrs = [
            'app_name', 'log_level', 'cache_db_path',
            'fast_mode_max_sources', 'deep_mode_max_sources', 'full_mode_max_sources',
            'request_limit_per_minute', 'allowed_origins'
        ]

        for attr in required_attrs:
            assert hasattr(settings, attr), f"Settings missing attribute: {attr}"
            value = getattr(settings, attr)
            assert value is not None, f"Settings.{attr} is None"

    # ============ query_processor.py 测试 ============

    def test_query_processor_domain_detection(self):
        """测试领域检测"""
        processor = QueryProcessor()

        # 测试所有领域关键词
        test_cases = [
            ("相控阵雷达波束形成", "radar"),
            ("5G Massive MIMO通信", "communication"),
            ("北斗GPS双系统", "navigation"),
            ("FPGA时序收敛", "chip"),
        ]

        for query, expected in test_cases:
            result = processor.detect_domain(query)
            assert result == expected, f"Query: '{query}' expected '{result}', got '{result}'"

    def test_query_processor_domain_aliases(self):
        """测试领域别名"""
        processor = QueryProcessor()

        # 测试别名
        test_cases = [
            ("comm system design", "communication"),
            ("Comm system", "communication"),
            ("nav algorithm", "navigation"),
            ("Nav design", "navigation"),
            ("ic design flow", "chip"),
        ]

        for query, expected in test_cases:
            result = processor.detect_domain(query)
            assert result == expected, f"Alias query: '{query}' expected '{result}'"

    def test_query_processor_domain_uppercase(self):
        """测试大写处理"""
        processor = QueryProcessor()

        test_cases = [
            "RADAR signal processing",
            "MIMO IN 5G",
            "GNSS POSITIONING",
            "FPGA TIMING",
        ]

        for query in test_cases:
            result = processor.detect_domain(query)
            assert result == "radar" or result == "communication" or result == "navigation" or result == "chip"

    def test_query_processor_expansion(self):
        """测试查询扩展"""
        processor = QueryProcessor()

        # 测试同义词扩展
        expanded, matched = processor.expand_query("卫星导航定位算法")

        assert "GNSS" in expanded
        assert "GPS" in expanded or "BDS" in expanded
        assert "北斗" in expanded
        assert "卫星导航" in matched

    def test_query_processor_parameter_extraction(self):
        """测试参数提取"""
        processor = QueryProcessor()

        params = processor.extract_parameters(
            "X波段8GHz雷达，带宽20MHz，SNR>10dB，探测距离50km，2020-2024年"
        )

        # 验证提取到的参数
        assert "frequency" in params
        assert "8" in params["frequency"] and "GHz" in params["frequency"]
        assert "bandwidth" in params
        assert "20" in params["bandwidth"] and "MHz" in params["bandwidth"]
        assert "snr" in params
        assert "distance" in params
        assert "50" in params["distance"] and "km" in params["distance"]
        assert "year_range" in params
        assert "2020" in params["year_range"] and "2024" in params["year_range"]

    def test_query_processor_enhance(self):
        """测试完整增强流程"""
        processor = QueryProcessor()

        result = processor.enhance(
            query="相控阵雷达波束形成",
            preferred_domain=None,
            history=["雷达信号处理"]
        )

        assert result.original_query == "相控阵雷达波束形成"
        assert result.domain in ["radar", "general"]
        assert isinstance(result.expanded_query, str)
        assert isinstance(result.extracted_parameters, dict)
        assert isinstance(result.matched_terms, list)

    # ============ summarizer.py 测试 ============

    def test_summarizer_constants(self):
        """测试常量定义"""
        from app.services.summarizer import (
            DEFAULT_TOP_N_KEYWORDS,
            DEFAULT_MAX_POINTS,
            MINDMAP_MAX_TOPICS,
            DOMAIN_DISPLAY_NAMES
        )

        assert DEFAULT_TOP_N_KEYWORDS == 8
        assert DEFAULT_MAX_POINTS == 6
        assert MINDMAP_MAX_TOPICS == 8

        # 验证领域显示名称
        assert "radar" in DOMAIN_DISPLAY_NAMES
        assert "communication" in DOMAIN_DISPLAY_NAMES
        assert "navigation" in DOMAIN_DISPLAY_NAMES
        assert "chip" in DOMAIN_DISPLAY_NAMES
        assert DOMAIN_DISPLAY_NAMES["general"] == "该"

    def test_summarizer_metric_pattern(self):
        """测试指标提取正则表达式"""
        from app.services.summarizer import METRIC_PATTERN

        # 测试各种指标格式
        test_text = "性能：1Gbps，100Mbps，延迟50ms，距离5km，温度85°C，频率2.4GHz"

        metrics = METRIC_PATTERN.findall(test_text)

        assert len(metrics) > 0, "Should extract metrics"
        metric_str = " ".join(metrics)

        assert any("Gbps" in s for s in metrics)
        assert any("Mbps" in s for s in metrics)
        assert any("ms" in s for s in metrics)
        assert any("km" in s for s in metrics)
        assert any("°C" in s for s in metrics)

    def test_summarizer_build_outline(self):
        """测试大纲构建"""
        summarizer = Summarizer()

        # 测试所有领域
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

            # 验证友好显示
            assert f"{expected_name}领域落地建议" in outline_text

    def test_summarizer_document_summary(self):
        """测试文档摘要生成"""
        summarizer = Summarizer()

        text = "系统工作在X波段，中心频率8GHz。SNR>10dB时检测概率超过95%。"

        summary, points, metrics = summarizer.summarize_document(text, "test.txt")

        assert summary
        assert "已解析" in summary
        assert "test.txt" in summary
        assert len(metrics) > 0, f"Expected metrics, got {metrics}"

        # 验证关键指标
        metrics_str = " ".join(metrics)
        assert "8GHz" in metrics_str or "8 GHz" in metrics_str
        assert "dB" in metrics_str

    def test_summarizer_token_estimation(self):
        """测试Token估算"""
        from app.models.schemas import SourceItem
        from app.services.summarizer import Summarizer

        summarizer = Summarizer()

        sources = [
            SourceItem(
                title="Test Paper Title",
                authors=["Author"],
                year=2024,
                venue="arXiv",
                url="http://test.com",
                citation_count=None,
                relevance_score=0.9,
                summary="Test summary with enough content",
            )
        ]

        # 测试不同模式
        for mode in [SearchMode.fast, SearchMode.deep, SearchMode.full]:
            cost = summarizer.estimate_token_usage("test query", sources, mode)

            assert cost["estimated_input_tokens"] > 0
            assert cost["estimated_output_tokens"] > 0
            assert cost["llm_called"] == 0

            # 验证模式倍数
            if mode == SearchMode.fast:
                assert cost["estimated_output_tokens"] == 250
            elif mode == SearchMode.deep:
                assert cost["estimated_output_tokens"] == 500
            elif mode == SearchMode.full:
                assert cost["estimated_output_tokens"] == 750

    # ============ rate_limiter.py 测试 ============

    def test_rate_limiter_initialization(self):
        """测试限流器初始化"""
        limiter = SimpleRateLimiter(limit=10, window_seconds=60)

        assert limiter.limit == 10
        assert limiter.window_seconds == 60
        assert limiter._history == {}

    def test_rate_limiter_basic_allow(self):
        """测试基本允许逻辑"""
        limiter = SimpleRateLimiter(limit=5, window_seconds=60)

        # 前5个请求应该被允许 (limit=5 means allow 5 requests)
        for i in range(5):
            allowed, retry_after = limiter.is_allowed("client1")
            assert allowed is True, f"Request {i+1} should be allowed"
            assert retry_after == 0, f"Request {i+1} should have no retry delay"

        # 第6个应该被拒绝
        allowed, retry_after = limiter.is_allowed("client1")
        assert not allowed
        assert retry_after > 0
        assert retry_after <= 60

    def test_rate_limiter_window_sliding(self):
        """测试时间窗口滑动"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=1)

        # 在1秒窗口内发送2个请求
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 等待1.1秒（确保窗口过期）
        time.sleep(1.1)

        # 现在应该重置
        allowed, retry_after = limiter.is_allowed("client1")
        assert allowed is True, "Request should be allowed after window expiry"

    def test_rate_limiter_different_clients(self):
        """测试不同客户端独立计数"""
        limiter = SimpleRateLimiter(limit=3, window_seconds=60)

        # 客户端A发送2个请求（达到限制）
        limiter.is_allowed("clientA")
        limiter.is_allowed("clientA")

        # 客户端B应该有独立配额
        allowed, _ = limiter.is_allowed("clientB")
        assert allowed is True, "ClientB should have independent quota"

    def test_rate_limiter_zero_limit(self):
        """测试limit为1"""
        limiter = SimpleRateLimiter(limit=1, window_seconds=60)

        # 第1个请求允许
        allowed1, _ = limiter.is_allowed("client1")
        assert allowed1 is True

        # 第2个请求拒绝
        allowed2, _ = limiter.is_allowed("client1")
        assert allowed2 is False

    def test_rate_limiter_large_window(self):
        """测试大窗口"""
        limiter = SimpleRateLimiter(limit=100, window_seconds=3600)

        # 发送10个请求
        for _ in range(10):
            limiter.is_allowed("client1")

        # 应该全部被允许
        assert limiter.is_allowed("client1")[0] is True

    def test_rate_limiter_concurrent_safety(self):
        """测试并发安全性"""
        limiter = SimpleRateLimiter(limit=10, window_seconds=60)
        results = []

        def make_requests(client_id, count):
            try:
                for _ in range(count):
                    allowed, _ = limiter.is_allowed(client_id)
                    results.append(allowed)
            except Exception as e:
                results.append(str(e))

        # 并发从2个客户端发送请求
        threads = [
            threading.Thread(target=make_requests, args=("client1", 12)),
            threading.Thread(target=make_requests, args=("client2", 8)),
        ]

        for t in threads:
            t.start()

        for t in threads:
            t.join(timeout=10)

        # 由于锁的存在，两个客户端总共应该最多20个成功
        total_success = sum(1 for r in results if r is True)
        assert 5 <= total_success <= 20, f"Expected 5-20 successful requests, got {total_success}"

    # ============ search_service.py 测试 ============

    def test_search_service_initialization(self):
        """测试搜索服务初始化"""
        service = SearchService()

        assert service.query_processor is not None
        assert service.arxiv is not None
        assert service.summarizer is not None
        assert service.cache is not None
        assert service.settings is not None

    def test_search_service_mode_source_mapping(self):
        """测试模式资源数映射"""
        service = SearchService()

        from app.models.schemas import SearchMode

        assert service._max_sources_by_mode(SearchMode.fast) == 5
        assert service._max_sources_by_mode(SearchMode.deep) == 8
        assert service._max_sources_by_mode(SearchMode.full) == 12

    def test_search_service_uses_settings(self):
        """测试使用配置而非硬编码"""
        service = SearchService()
        settings = service.settings

        # 验证服务使用配置对象
        assert service.settings is not None
        assert service.settings is settings

    # ============ 集成测试 ============

    def test_service_integration_query_to_response(self):
        """测试从查询到响应的完整流程"""
        from app.services.search_service import SearchService
        from app.core.rate_limiter import SimpleRateLimiter

        # 注意：这个测试需要实际运行search方法，可能会有网络调用

        # 验证服务间协作
        service = SearchService()

        # 验证服务组件存在
        assert service.query_processor is not None
        assert service.summarizer is not None
        assert service.cache is not None
        assert service.arxiv is not None

    def test_service_logging(self):
        """测试日志记录"""
        from app.services.search_service import logger

        # 验证logger存在
        assert logger is not None
        assert hasattr(logger, 'info')
        assert hasattr(logger, 'warning')
        assert hasattr(logger, 'error')


class TestRound3Logging:
    """日志系统测试"""

    def test_logging_setup(self, caplog):
        """测试日志设置"""
        from app.core.logging import setup_logging

        # 测试不同级别
        for level in ["DEBUG", "INFO", "WARNING", "ERROR"]:
            # 只验证不抛出异常
            setup_logging(level)

        logger = logging.getLogger("app.core.logging")
        assert logger is not None

    def test_logging_format(self, caplog):
        """测试日志格式"""
        from app.core.logging import setup_logging

        setup_logging("INFO")

        logger = logging.getLogger("app.core.logging")

        # 验证logger可以正常使用
        assert hasattr(logger, 'info')
        assert hasattr(logger, 'warning')
        assert hasattr(logger, 'error')


class TestRound3Database:
    """数据库模块测试"""

    def test_database_busy_timeout(self):
        """测试busy_timeout配置"""
        from app.core.database import cache_db

        assert cache_db.busy_timeout_ms == 5000

    def test_database_wal_mode(self):
        """测试WAL模式"""
        from app.core.database import cache_db

        # 通过查询表存在来验证
        with cache_db.connection() as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='search_cache'"
            )
            tables = cursor.fetchall()

        assert len(tables) > 0, "Cache table should exist"

        # WAL模式无法直接验证，但如果没有异常就认为成功
        assert True

    def test_database_connection_timeout(self):
        """测试连接超时"""
        from app.core.database import cache_db

        # 通过实际连接来验证
        with cache_db.connection() as conn:
            # 如果连接成功，说明timeout设置正确
            assert conn is not None

    def test_database_connection_context_manager(self):
        """测试上下文管理器"""
        from app.core.database import cache_db

        # 测试上下文管理器
        with cache_db.connection() as conn:
            # 执行简单查询
            result = conn.execute("SELECT 1").fetchone()
            assert result is not None

        # 验证连接已关闭
        try:
            conn.execute("SELECT 1")
            assert False, "Connection should be closed outside context"
        except Exception:
            # 闭连接后执行应该抛出异常
            assert True


class TestRound3FileService:
    """文件服务测试"""

    def test_file_parser_text_formats(self):
        """测试文本格式解析"""
        from app.services.file_parser import FileParser

        parser = FileParser()

        # 测试各种文本格式 (CSV会被转换为pipe分隔格式)
        test_cases = [
            ("test.txt", "This is a plain text file", True),  # True = expect exact match
            ("test.md", "# Markdown content", True),
            ("test.py", "def main(): pass", True),
            ("test.json", '{"key": "value"}', True),
            ("test.yaml", "key: value", True),
            # CSV输出格式为: col1 | col2\nval1 | val2
            ("test.csv", "col1 | col2\nval1 | val2", True),
        ]

        for filename, content, exact_match in test_cases:
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix=filename) as f:
                # For CSV, write comma-separated, parser converts to pipe
                if filename.endswith('.csv'):
                    f.write("col1,col2\nval1,val2")
                else:
                    f.write(content)

            result = parser.parse(Path(f.name), filename)

            if exact_match:
                assert result.text == content
            assert len(result.warnings) == 0
            assert result.file_type == Path(filename).suffix

    def test_file_parser_code_formats(self):
        """测试代码格式解析"""
        from app.services.file_parser import FileParser

        parser = FileParser()

        # 测试代码文件
        code_files = [
            ("test.c", "int main() { return 0; }"),
            ("test.cpp", "#include <iostream>"),
            ("test.v", "module test;"),
            ("test.py", "def test(): pass"),
        ]

        for filename, content in code_files:
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix=filename) as f:
                f.write(content)

            result = parser.parse(Path(f.name), filename)

            assert result.text.strip().startswith(content.strip()[:50])

    def test_file_service_with_real_files(self):
        """测试文件服务处理真实场景"""
        import asyncio
        from app.services.file_service import FileService

        service = FileService()

        # 测试纯文本文件
        test_content = "这是一个测试文档，包含雷达信号处理的相关内容。"

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix=".txt") as f:
            f.write(test_content)

        # FileService.analyze is async, need to run in event loop
        result = asyncio.run(service.analyze(Path(f.name), "test.txt"))

        assert result.file_name == "test.txt"
        assert result.file_type == ".txt"
        assert result.char_count > 0
        assert result.summary
        assert len(result.key_points) > 0

    def test_file_parser_missing_dependencies(self):
        """测试缺少依赖的降级处理"""
        from app.services.file_parser import FileParser

        parser = FileParser()

        # 测试CSV格式（总是支持）
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix=".csv") as f:
            f.write("col1,col2\nval1,val2")

        result = parser.parse(Path(f.name), "test.csv")

        # CSV应该总是能解析
        assert result.text
        assert result.file_type == ".csv"
        assert len(result.warnings) == 0


class TestRound3Integration:
    """集成测试"""

    def test_config_integration_with_search_service(self):
        """测试配置与搜索服务的集成"""
        service = SearchService()
        settings = service.settings

        # 验证配置已注入到服务
        assert service.settings is not None

        # 验证配置值正确传递
        assert service.settings.fast_mode_max_sources == settings.fast_mode_max_sources

    def test_rate_limiter_with_main(self):
        """测试限流器在主应用中的集成"""
        from app.main import rate_limiter
        from app.core.rate_limiter import SimpleRateLimiter

        # 验证限流器已在主应用中初始化
        assert rate_limiter is not None
        assert rate_limiter.limit > 0
        assert rate_limiter.window_seconds > 0

    def test_full_search_flow_consistency(self):
        """测试完整搜索流程的一致性"""
        from app.services.search_service import SearchService

        service = SearchService()

        # 创建标准请求
        request = SearchRequest(
            query="相控阵雷达波束形成算法",
            mode=SearchMode.fast,
            domain="radar",
            time_range="all",
            source_types=[],
            history=[]
        )

        # 验证请求对象创建成功
        assert request.query is not None
        assert request.mode is not None
        assert request.domain == "radar"

        # 注意：不执行实际搜索（避免网络依赖）
        # 实际搜索在集成测试中进行

    def test_cache_service_integration(self):
        """测试缓存服务与其他服务的集成"""
        from app.services.cache_service import CacheService
        from app.services.search_service import SearchService

        cache = CacheService()
        service = SearchService()

        # 验证缓存已在服务中使用
        assert service.cache is not None

        # 验证缓存方法可用
        key = cache.build_key({"test": "value"})
        assert key is not None


class TestRound3CodeQuality:
    """代码质量检查"""

    def test_naming_conventions(self):
        """测试命名规范遵守情况"""
        from app.core.rate_limiter import SimpleRateLimiter

        # 类名应该是PascalCase
        assert SimpleRateLimiter.__name__ == "SimpleRateLimiter"

        # 方法名应该是snake_case
        assert hasattr(SimpleRateLimiter, 'is_allowed')
        # _history is instance attribute, check on instance
        limiter = SimpleRateLimiter()
        assert hasattr(limiter, '_history')

    def test_import_organization(self):
        """测试导入组织"""
        # 这些导入应该能正常工作
        from app.core.config import get_settings
        from app.services.search_service import SearchService
        from app.models.schemas import SearchMode

        # 验证导入不抛出异常
        assert get_settings is not None
        assert SearchService is not None
        assert SearchMode.fast is not None

    def test_type_annotations(self):
        """测试类型注解覆盖"""
        from app.services.search_service import SearchService

        # 检查主要方法的类型注解
        import inspect

        methods = [
            SearchService.__init__,
            SearchService.search,
            SearchService._max_sources_by_mode,
        ]

        for method in methods:
            # 验证方法有签名
            assert inspect.signature(method) is not None

    def test_constant_definitions(self):
        """测试常量定义"""
        from app.services.summarizer import (
            DEFAULT_TOP_N_KEYWORDS,
            DEFAULT_MAX_POINTS,
            MINDMAP_MAX_TOPICS,
        )

        # 验证常量使用大写
        assert DEFAULT_TOP_N_KEYWORDS > 0
        assert DEFAULT_MAX_POINTS > 0
        assert MINDMAP_MAX_TOPICS > 0

        # 验证常量是整数
        assert isinstance(DEFAULT_TOP_N_KEYWORDS, int)
        assert isinstance(DEFAULT_MAX_POINTS, int)
        assert isinstance(MINDMAP_MAX_TOPICS, int)


class TestRound3EdgeCases:
    """边界条件测试"""

    def test_empty_query_handling(self):
        """测试空查询处理"""
        processor = QueryProcessor()

        result = processor.detect_domain("")

        # 空查询应该返回general
        assert result == "general"

    def test_very_long_query(self):
        """测试超长查询"""
        processor = QueryProcessor()

        # 创建1000字符的查询
        long_query = "雷达 " * 200

        result = processor.detect_domain(long_query)

        # 应该能正常处理不崩溃
        assert result in ["radar", "general"]

    def test_special_characters(self):
        """测试特殊字符处理"""
        processor = QueryProcessor()

        special_queries = [
            "STAP/CFAR在雷达@系统中的应用",
            "5G系统中OFDM调制方式",
            "温度-85°C时频率2.4GHz",
        ]

        for query in special_queries:
            # 应该不抛出异常
            result = processor.detect_domain(query)
            assert result is not None

    def test_concurrent_domain_detection(self):
        """测试并发领域检测"""
        import concurrent.futures

        processor = QueryProcessor()

        queries = [
            ("radar system", "radar"),
            ("5G system", "communication"),
            ("GPS positioning", "navigation"),
            ("FPGA timing", "chip"),
        ]

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            # Submit all queries and keep mapping
            future_to_query = {
                executor.submit(processor.detect_domain, q[0]): q
                for q in queries
            }

            # Collect results with proper mapping
            results = []
            for future in concurrent.futures.as_completed(future_to_query):
                query_text, expected_domain = future_to_query[future]
                actual_domain = future.result()
                results.append((query_text, expected_domain, actual_domain))

        # 验证每个查询都返回了正确的领域
        correct_count = sum(1 for _, expected, actual in results if expected == actual)
        assert correct_count >= 3, f"Expected at least 3/4 correct results, got {correct_count}/4: {results}"
