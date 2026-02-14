"""
QueryProcessor 扩展测试
测试查询处理的各种场景和边界条件
"""

import pytest
from app.services.query_processor import QueryProcessor, EnhancedQuery


class TestQueryProcessor:
    """QueryProcessor 测试套件"""

    @pytest.fixture
    def processor(self):
        return QueryProcessor()

    # ============ 领域识别测试 ============

    def test_detect_domain_radar(self, processor):
        """测试雷达领域识别"""
        result = processor.detect_domain("相控阵雷达中的STAP复杂度优化")
        assert result == "radar"

    def test_detect_domain_communication(self, processor):
        """测试通信领域识别"""
        result = processor.detect_domain("5G Massive MIMO系统设计")
        assert result == "communication"

    def test_detect_domain_navigation(self, processor):
        """测试导航领域识别"""
        result = processor.detect_domain("北斗GPS双系统融合定位算法")
        assert result == "navigation"

    def test_detect_domain_chip(self, processor):
        """测试芯片领域识别"""
        result = processor.detect_domain("FPGA时序收敛与UVM验证")
        assert result == "chip"

    def test_detect_domain_general(self, processor):
        """测试通用领域识别"""
        result = processor.detect_domain("机器学习在图像识别中的应用")
        assert result == "general"

    def test_detect_domain_preferred(self, processor):
        """测试用户指定优先领域"""
        result = processor.detect_domain(
            "机器学习算法",
            preferred_domain="radar"
        )
        assert result == "radar"

    def test_detect_domain_empty_query(self, processor):
        """测试空查询处理"""
        result = processor.detect_domain("")
        assert result == "general"

    def test_detect_domain_case_insensitive(self, processor):
        """测试大小写不敏感"""
        result1 = processor.detect_domain("RADAR signal processing")
        result2 = processor.detect_domain("radar signal processing")
        assert result1 == result2 == "radar"

    # ============ 查询扩展测试 ============

    def test_expand_query_synonyms_gnss(self, processor):
        """测试GNSS相关词扩展"""
        expanded, matched = processor.expand_query("卫星导航定位算法")
        assert "GNSS" in expanded
        assert "GPS" in expanded
        assert "卫星导航" in matched

    def test_expand_query_synonyms_mimo(self, processor):
        """测试MIMO相关词扩展"""
        expanded, matched = processor.expand_query("Massive MIMO波束赋形")
        assert "大规模MIMO" in expanded or "多天线" in expanded

    def test_expand_query_no_synonyms(self, processor):
        """测试无同义词查询"""
        expanded, matched = processor.expand_query("深度学习算法")
        # 不应该有匹配的同义词
        assert len(matched) == 0

    def test_expand_query_deduplication(self, processor):
        """测试去重功能"""
        expanded, _ = processor.expand_query("GNSS GPS positioning")
        # 检查没有重复项
        parts = expanded.split(" ; ")
        assert len(parts) == len(set(parts))

    # ============ 参数提取测试 ============

    def test_extract_parameters_frequency(self, processor):
        """测试频率参数提取"""
        params = processor.extract_parameters("系统工作在2.4GHz频段")
        assert "frequency" in params
        assert "2.4" in params["frequency"]
        assert "GHz" in params["frequency"]

    def test_extract_parameters_bandwidth(self, processor):
        """测试带宽参数提取"""
        params = processor.extract_parameters("带宽为20MHz")
        assert "bandwidth" in params
        assert "20" in params["bandwidth"]

    def test_extract_parameters_year_range(self, processor):
        """测试年份范围提取"""
        params = processor.extract_parameters("查找2020-2024年间关于MIMO的论文")
        assert "year_range" in params
        assert "2020" in params["year_range"]
        assert "2024" in params["year_range"]

    def test_extract_parameters_snr(self, processor):
        """测试信噪比参数提取"""
        params = processor.extract_parameters("系统要求SNR > 10 dB")
        assert "snr" in params
        assert "10" in params["snr"]

    def test_extract_parameters_distance(self, processor):
        """测试距离参数提取"""
        params = processor.extract_parameters("探测距离达到50km")
        assert "distance" in params
        assert "50" in params["distance"]

    def test_extract_parameters_multiple(self, processor):
        """测试多参数同时提取"""
        params = processor.extract_parameters("X波段8GHz雷达，探测距离>200km")
        assert "frequency" in params
        assert "distance" in params

    def test_extract_parameters_no_match(self, processor):
        """测试无参数匹配"""
        params = processor.extract_parameters("这是一个普通查询")
        assert len(params) == 0

    def test_extract_parameters_edge_case_units(self, processor):
        """测试单位边界情况"""
        # 测试不同大小写
        params1 = processor.extract_parameters("2.4 GHz")
        params2 = processor.extract_parameters("2.4 ghz")
        assert "frequency" in params1

    # ============ 综合增强测试 ============

    def test_enhance_complete_flow(self, processor):
        """测试完整增强流程"""
        result = processor.enhance(
            query="相控阵雷达波束形成",
            preferred_domain=None,
            history=[]
        )

        assert isinstance(result, EnhancedQuery)
        assert result.original_query == "相控阵雷达波束形成"
        assert result.domain == "radar"
        assert result.expanded_query  # 非空
        assert isinstance(result.extracted_parameters, dict)
        assert isinstance(result.matched_terms, list)

    def test_enhance_with_history(self, processor):
        """测试带历史上下文的增强"""
        result = processor.enhance(
            query="计算复杂度如何？",
            preferred_domain=None,
            history=["相控阵雷达", "STAP算法"]
        )

        # 检查历史是否被整合
        assert "STAP算法" in result.expanded_query or "相控阵雷达" in result.expanded_query

    def test_enhance_with_parameters(self, processor):
        """测试带参数的查询增强"""
        result = processor.enhance(
            query="5G系统中3.5GHz频段的Massive MIMO技术",
            preferred_domain="communication",
            history=[]
        )

        assert result.domain == "communication"
        assert "frequency" in result.extracted_parameters

    # ============ 边界条件测试 ============

    def test_very_long_query(self, processor):
        """测试超长查询"""
        long_query = "雷达 " * 200
        result = processor.detect_domain(long_query)
        assert result == "radar"

    def test_special_characters(self, processor):
        """测试特殊字符处理"""
        query = "STAP/CFAR在雷达@#$%中的应用"
        result = processor.enhance(query, None, [])
        assert result.original_query == query

    def test_unicode_characters(self, processor):
        """测试Unicode字符处理"""
        query = "雷达信号处理中的数学模型：∑(x²)"
        result = processor.enhance(query, None, [])
        assert result.original_query == query

    # ============ 集成测试 ============

    def test_radar_full_pipeline(self, processor):
        """测试雷达领域完整处理流程"""
        query = "相控阵雷达在X波段8GHz下的STAP波束形成算法"
        result = processor.enhance(query, None, [])

        assert result.domain == "radar"
        assert "frequency" in result.extracted_parameters
        # STAP 应该被识别为领域关键词

    def test_communication_full_pipeline(self, processor):
        """测试通信领域完整处理流程"""
        query = "5G系统中使用OFDM调制的Massive MIMO性能分析"
        result = processor.enhance(query, None, [])

        assert result.domain == "communication"
        # 应该匹配到 OFDM 和 MIMO 相关词

    def test_navigation_full_pipeline(self, processor):
        """测试导航领域完整处理流程"""
        query = "北斗与GPS双系统GNSS融合的RTK定位精度分析"
        result = processor.enhance(query, None, [])

        assert result.domain == "navigation"
        # 应该匹配到导航相关同义词

    def test_chip_full_pipeline(self, processor):
        """测试芯片领域完整处理流程"""
        query = "使用Verilog设计的FPGA ASIC SoC时序优化"
        result = processor.enhance(query, None, [])

        assert result.domain == "chip"
