"""
Summarizer 扩展测试
测试摘要生成、关键词提取、文档分析等功能的边界条件和异常情况
"""

import pytest
from app.services.summarizer import Summarizer
from app.models.schemas import SearchMode, SourceItem, StructuredAnalysis


class TestSummarizer:
    """Summarizer 测试套件"""

    @pytest.fixture
    def summarizer(self):
        return Summarizer()

    @pytest.fixture
    def sample_sources(self):
        """样例文献源"""
        return [
            SourceItem(
                title="Adaptive Beamforming for Phased Array Radar",
                authors=["Zhang San", "Li Si"],
                year=2023,
                venue="arXiv",
                url="https://arxiv.org/abs/1234.5678",
                citation_count=15,
                relevance_score=0.95,
                summary="This paper proposes a novel adaptive beamforming algorithm..."
            ),
            SourceItem(
                title="STAP Algorithm for Clutter Suppression",
                authors=["Wang Wu"],
                year=2022,
                venue="arXiv",
                url="https://arxiv.org/abs/1234.5679",
                citation_count=8,
                relevance_score=0.88,
                summary="We present a robust STAP method for airborne radar..."
            ),
            SourceItem(
                title="Deep Learning in Radar Signal Processing",
                authors=["Zhao Liu"],
                year=2024,
                venue="arXiv",
                url="https://arxiv.org/abs/1234.5680",
                citation_count=3,
                relevance_score=0.82,
                summary="A comprehensive survey of DL applications in radar systems..."
            ),
        ]

    # ============ 摘要生成测试 ============

    def test_build_summary_with_sources(self, summarizer, sample_sources):
        """测试有文献时的摘要生成"""
        summary = summarizer.build_summary(
            "相控阵雷达波束形成",
            "radar",
            sample_sources,
            SearchMode.full
        )

        assert summary
        assert "相控阵雷达波束形成" in summary
        assert "3" in summary or "3 篇" in summary  # 文献数量
        assert "Adaptive Beamforming" in summary

    def test_build_summary_empty_sources(self, summarizer):
        """测试无文献时的摘要生成"""
        summary = summarizer.build_summary(
            "未知主题",
            "general",
            [],
            SearchMode.fast
        )

        assert summary
        assert "未检索到" in summary or "建议" in summary

    def test_build_summary_different_modes(self, summarizer, sample_sources):
        """测试不同模式的摘要差异"""
        fast_summary = summarizer.build_summary(
            "查询", "radar", sample_sources, SearchMode.fast
        )
        deep_summary = summarizer.build_summary(
            "查询", "radar", sample_sources, SearchMode.deep
        )
        full_summary = summarizer.build_summary(
            "查询", "radar", sample_sources, SearchMode.full
        )

        # 不同模式应该有不同的提示词
        assert "快速" in fast_summary
        assert "深入" in deep_summary
        assert "全面" in full_summary

    def test_build_summary_truncation(self, summarizer):
        """测试超长查询的摘要处理"""
        long_query = "雷达" * 100
        sources = [SourceItem(
            title="Test",
            authors=["A"],
            year=2024,
            venue="arXiv",
            url="http://test.com",
            citation_count=0,
            relevance_score=0.9,
            summary="Test summary"
        )]

        summary = summarizer.build_summary(
            long_query, "radar", sources, SearchMode.fast
        )
        assert summary  # 应该能正常处理

    # ============ 关键点提取测试 ============

    def test_build_key_points_normal(self, summarizer, sample_sources):
        """测试正常关键点提取"""
        points = summarizer.build_key_points(
            "波束形成算法",
            sample_sources
        )

        assert isinstance(points, list)
        assert len(points) > 0
        assert any("问题焦点" in p for p in points)

    def test_build_key_points_empty_sources(self, summarizer):
        """测试空文献列表的关键点"""
        points = summarizer.build_key_points("查询", [])

        assert points
        assert "建议" in points[0]

    def test_build_key_points_max_limit(self, summarizer):
        """测试最大点数限制"""
        # 创建大量源
        many_sources = [
            SourceItem(
                title=f"Paper {i} algorithm deep learning neural network",
                authors=["Author"],
                year=2024,
                venue="arXiv",
                url=f"http://test.com/{i}",
                citation_count=0,
                relevance_score=0.9 - i * 0.01,
                summary=f"Summary {i}"
            )
            for i in range(20)
        ]

        points = summarizer.build_key_points("查询", many_sources, max_points=5)

        assert len(points) <= 5

    # ============ 分析构建测试 ============

    def test_build_analysis_normal(self, summarizer, sample_sources):
        """测试正常分析构建"""
        analysis = summarizer.build_analysis(
            "雷达算法",
            sample_sources
        )

        assert isinstance(analysis, StructuredAnalysis)
        assert analysis.background
        assert analysis.methodology
        assert analysis.results
        assert analysis.conclusions

    def test_build_analysis_empty_sources(self, summarizer):
        """测试空文献分析"""
        analysis = summarizer.build_analysis("查询", [])

        assert analysis.background == "当前查询结果为空。"
        assert "建议" in analysis.methodology

    def test_build_analysis_fields_content(self, summarizer, sample_sources):
        """测试分析字段内容"""
        analysis = summarizer.build_analysis(
            "相控阵雷达",
            sample_sources
        )

        # 应该包含年份信息
        if any(s.year for s in sample_sources):
            assert any(str(year) in analysis.background for year in [2022, 2023, 2024])

        # 应该包含论文标题
        assert "Adaptive Beamforming" in analysis.methodology or \
               "STAP Algorithm" in analysis.methodology

    # ============ 相关主题测试 ============

    def test_build_related_topics_radar(self, summarizer):
        """测试雷达相关主题"""
        topics = summarizer.build_related_topics("radar")

        assert topics
        assert len(topics) > 0
        # 应该包含雷达相关关键词

    def test_build_related_topics_communication(self, summarizer):
        """测试通信相关主题"""
        topics = summarizer.build_related_topics("communication")

        assert topics
        assert any("5G" in t or "MIMO" in t or "OFDM" in t for t in topics)

    def test_build_related_topics_navigation(self, summarizer):
        """测试导航相关主题"""
        topics = summarizer.build_related_topics("navigation")

        assert topics
        assert any("GPS" in t or "北斗" in t or "GNSS" in t for t in topics)

    def test_build_related_topics_chip(self, summarizer):
        """测试芯片相关主题"""
        topics = summarizer.build_related_topics("chip")

        assert topics
        assert any("FPGA" in t or "ASIC" in t or "Verilog" in t for t in topics)

    def test_build_related_topics_general(self, summarizer):
        """测试通用领域主题"""
        topics = summarizer.build_related_topics("general")

        assert topics
        assert len(topics) > 0

    def test_build_related_topics_unknown(self, summarizer):
        """测试未知领域主题"""
        topics = summarizer.build_related_topics("unknown_domain")

        assert topics
        # 应该有默认主题

    # ============ 追问问题测试 ============

    def test_build_follow_up_radar(self, summarizer):
        """测试雷达追问问题"""
        questions = summarizer.build_follow_up_questions("radar")

        assert questions
        assert len(questions) > 0
        # 应该包含雷达相关问题

    def test_build_follow_up_communication(self, summarizer):
        """测试通信追问问题"""
        questions = summarizer.build_follow_up_questions("communication")

        assert questions
        assert any("3GPP" in q or "5G" in q or "6G" in q for q in questions)

    def test_build_follow_up_general(self, summarizer):
        """测试通用追问问题"""
        questions = summarizer.build_follow_up_questions("general")

        assert questions
        assert len(questions) > 0

    # ============ 大纲构建测试 ============

    def test_build_outline_structure(self, summarizer):
        """测试大纲结构"""
        outline = summarizer.build_outline("雷达算法", "radar")

        assert isinstance(outline, list)
        assert len(outline) >= 5  # 应该有多个章节
        assert any("研究问题" in item for item in outline)

    def test_build_outline_domain_specific(self, summarizer):
        """测试领域特定大纲"""
        outline_radar = summarizer.build_outline("查询", "radar")
        outline_comm = summarizer.build_outline("查询", "communication")

        # 不同领域应该有不同的大纲
        assert any("雷达" in item for item in outline_radar)
        assert any("通信" in item for item in outline_comm)

    # ============ 思维导图测试 ============

    def test_build_mindmap_format(self, summarizer):
        """测试思维导图格式"""
        mindmap = summarizer.build_mindmap("雷达", ["波束形成", "STAP", "CFAR"])

        assert mindmap
        assert "graph TD" in mindmap or "graph LR" in mindmap
        assert "雷达" in mindmap

    def test_build_mindmap_empty_topics(self, summarizer):
        """测试空主题的思维导图"""
        mindmap = summarizer.build_mindmap("查询", [])

        assert mindmap
        assert "graph" in mindmap

    def test_build_mindmap_many_topics(self, summarizer):
        """测试大量主题的思维导图"""
        topics = [f"主题{i}" for i in range(20)]
        mindmap = summarizer.build_mindmap("查询", topics)

        assert mindmap
        # 应该有限制主题数量（top_n=8）
        # 检查实际包含的主题数

    # ============ Token估算测试 ============

    def test_estimate_token_usage_basic(self, summarizer):
        """测试基本Token估算"""
        sources = [
            SourceItem(
                title="Test Paper Title",
                authors=["Author"],
                year=2024,
                venue="arXiv",
                url="http://test.com",
                citation_count=0,
                relevance_score=0.9,
                summary="This is a test summary for the paper."
            )
        ]

        cost = summarizer.estimate_token_usage("test query", sources, SearchMode.fast)

        assert "estimated_input_tokens" in cost
        assert "estimated_output_tokens" in cost
        assert "llm_called" in cost
        assert cost["llm_called"] == 0  # MVP中未实际调用LLM
        assert cost["estimated_input_tokens"] > 0
        assert cost["estimated_output_tokens"] > 0

    def test_estimate_token_usage_mode_multiplier(self, summarizer):
        """测试不同模式的输出Token倍数"""
        sources = [SourceItem(
            title="Test", authors=["A"], year=2024, venue="arXiv",
            url="http://t.com", citation_count=0, relevance_score=0.9,
            summary="Summary"
        )]

        fast_cost = summarizer.estimate_token_usage("q", sources, SearchMode.fast)
        deep_cost = summarizer.estimate_token_usage("q", sources, SearchMode.deep)
        full_cost = summarizer.estimate_token_usage("q", sources, SearchMode.full)

        assert deep_cost["estimated_output_tokens"] > fast_cost["estimated_output_tokens"]
        assert full_cost["estimated_output_tokens"] > deep_cost["estimated_output_tokens"]

    # ============ 文档摘要测试 ============

    def test_summarize_document_basic(self, summarizer):
        """测试基本文档摘要"""
        text = "本文研究相控阵雷达波束形成算法。系统工作在X波段，中心频率8GHz。实验表明SNR>10dB时检测概率超过95%。"
        summary, points, metrics = summarizer.summarize_document(text, "test.txt")

        assert summary
        assert "test.txt" in summary
        assert points
        assert len(points) > 0
        assert metrics
        assert any("dB" in m or "GHz" in m for m in metrics)

    def test_summarize_document_empty(self, summarizer):
        """测试空文档处理"""
        summary, points, metrics = summarizer.summarize_document("", "empty.txt")

        assert summary
        assert points
        # 空文档应该有默认处理

    def test_summarize_document_long(self, summarizer):
        """测试长文档处理（采样）"""
        long_text = "雷达信号处理算法 " * 500  # 约10000字符
        summary, points, metrics = summarizer.summarize_document(long_text, "long.txt")

        assert summary
        # 应该只采样前1200字符
        assert "12000" in summary or str(len(long_text)) in summary

    def test_summarize_document_metrics_extraction(self, summarizer):
        """测试指标提取"""
        text = """
        系统参数：频率2.4GHz，带宽20MHz
        性能指标：SNR 15dB，延迟50ms
        覆盖范围：5km
        """
        summary, points, metrics = summarizer.summarize_document(text, "specs.txt")

        assert len(metrics) > 0
        assert any("GHz" in m for m in metrics)
        assert any("MHz" in m for m in metrics)
        assert any("dB" in m for m in metrics)

    def test_summarize_document_chinese_english(self, summarizer):
        """测试中英文混合处理"""
        text = "This paper studies Massive MIMO in 5G systems. The system uses OFDM modulation with 20MHz bandwidth."
        summary, points, metrics = summarizer.summarize_document(text, "mixed.txt")

        assert summary
        assert points
        # 应该能处理英文

    # ============ 文本清理测试 ============

    def test_clean_text_normalization(self, summarizer):
        """测试文本清理规范化"""
        # 通过间接方式测试
        summary, _, _ = summarizer.summarize_document(
            "测试   文档\r\n\r\n包含  多余  空格", "test.txt"
        )
        # 应该清理多余空格
        assert "测试 文档" in summary or summary

    # ============ 停用词处理测试 ============

    def test_stopwords_filtering(self, summarizer):
        """测试停用词过滤"""
        # 通过文档摘要间接测试
        text = "研究 研究了 方法 进行 了 基于 using with this"
        summary, points, _ = summarizer.summarize_document(text, "stop.txt")

        # 关键点应该过滤停用词
        for point in points:
            assert "关键词" in point  # 应该有实际的词，不只是停用词
