import re
from collections import Counter

from app.data.domain_knowledge import DOMAIN_KEYWORDS, FOLLOW_UP_TEMPLATES
from app.models.schemas import SearchMode, SourceItem, StructuredAnalysis

DEFAULT_TOP_N_KEYWORDS = 8
DEFAULT_MAX_POINTS = 6
MINDMAP_MAX_TOPICS = 8
METRIC_PATTERN = re.compile(
    r"\d+(?:\.\d+)?\s*(?:Gbps|Mbps|bit/s|GHz|MHz|kHz|Hz|dB|ms|km|m|s|%|°C|°F)",
    re.IGNORECASE,
)
DOMAIN_DISPLAY_NAMES = {
    "radar": "雷达",
    "communication": "通信",
    "navigation": "导航",
    "chip": "芯片设计",
    "general": "该",
}


class Summarizer:
    def _clean_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _extract_keywords(self, text: str, top_n: int = DEFAULT_TOP_N_KEYWORDS) -> list[str]:
        tokens = re.findall(r"[A-Za-z]{3,}|[\u4e00-\u9fff]{2,}", text)
        stop = {
            "以及", "研究", "方法", "系统", "进行", "通过", "用于", "based", "using", "with",
            "this", "that", "from", "study", "analysis", "paper", "results", "algorithm",
        }
        filtered = [tok.lower() for tok in tokens if tok.lower() not in stop]
        return [word for word, _ in Counter(filtered).most_common(top_n)]

    def build_summary(self, query: str, domain: str, sources: list[SourceItem], mode: SearchMode) -> str:
        if not sources:
            return "未检索到高相关文献，建议缩短查询并增加核心关键词（如算法名/标准号/频段参数）。"

        lead = sources[0]
        mode_hint = {
            SearchMode.fast: "快速模式给出核心结论",
            SearchMode.deep: "深入模式给出方法对比",
            SearchMode.full: "全面模式给出系统化梳理",
        }[mode]

        text = (
            f"围绕“{query}”，系统检索到 {len(sources)} 篇高相关文献。"
            f"{mode_hint}：当前证据显示最常见路径为“{lead.title}”所代表的方法线索，"
            f"并在近年研究中持续扩展。"
        )
        return self._clean_text(text)

    def build_key_points(self, query: str, sources: list[SourceItem], max_points: int = DEFAULT_MAX_POINTS) -> list[str]:
        if not sources:
            return ["建议调整关键词后重试。"]

        merged_text = " ".join([s.title + " " + s.summary for s in sources[:5]])
        keywords = self._extract_keywords(merged_text, top_n=max_points)
        points = [f"高频主题：{word}" for word in keywords]
        points.insert(0, f"问题焦点：{query}")
        return points[:max_points]

    def build_analysis(self, query: str, sources: list[SourceItem]) -> StructuredAnalysis:
        if not sources:
            return StructuredAnalysis(
                background="当前查询结果为空。",
                methodology="建议加入时间范围、算法名称、参数条件后重试。",
                results="暂无可比较结果。",
                conclusions="需补充检索证据。",
            )

        titles = [s.title for s in sources[:3]]
        years = [str(s.year) for s in sources if s.year]
        return StructuredAnalysis(
            background=f"围绕“{query}”检索到多篇文献，时间分布覆盖 {', '.join(sorted(set(years))[:5]) or '近年'}。",
            methodology=f"主要方法线索来自：{'; '.join(titles)}。",
            results="文献普遍关注算法性能、鲁棒性与复杂度之间的平衡，并在真实场景中评估泛化能力。",
            conclusions="可优先阅读高相关前3篇并建立对比表，再针对关键指标进行二次追问。",
        )

    def build_related_topics(self, domain: str) -> list[str]:
        keywords = DOMAIN_KEYWORDS.get(domain, [])
        if not keywords:
            return ["文献综述", "实验复现", "性能对比"]
        return keywords[:6]

    def build_follow_up_questions(self, domain: str) -> list[str]:
        return FOLLOW_UP_TEMPLATES.get(domain, FOLLOW_UP_TEMPLATES["general"])

    def build_outline(self, query: str, domain: str) -> list[str]:
        domain_display = DOMAIN_DISPLAY_NAMES.get(domain, domain)
        return [
            f"1. 研究问题定义：{query}",
            "2. 关键技术路线与代表方法",
            "3. 公开数据集/实验设定",
            "4. 性能指标与复杂度对比",
            "5. 局限性与未来方向",
            f"6. {domain_display}领域落地建议",
        ]

    def build_mindmap(self, query: str, related_topics: list[str]) -> str:
        children = "\n".join([f"  {query} --> {topic}" for topic in related_topics[:MINDMAP_MAX_TOPICS]])
        return f"graph TD\n{children}" if children else f"graph TD\n  root[{query}]"

    def estimate_token_usage(self, query: str, sources: list[SourceItem], mode: SearchMode) -> dict[str, int]:
        content_chars = len(query) + sum(len(s.title) + len(s.summary) for s in sources)
        estimated_input_tokens = max(1, content_chars // 4)
        multiplier = {
            SearchMode.fast: 1,
            SearchMode.deep: 2,
            SearchMode.full: 3,
        }[mode]
        return {
            "estimated_input_tokens": estimated_input_tokens,
            "estimated_output_tokens": 250 * multiplier,
            "llm_called": 0,
        }

    def summarize_document(self, text: str, filename: str) -> tuple[str, list[str], list[str]]:
        clean = self._clean_text(text)
        original_length = len(text)
        sample = clean[:1200]
        keywords = self._extract_keywords(sample, top_n=DEFAULT_TOP_N_KEYWORDS)
        metrics = METRIC_PATTERN.findall(clean)

        summary = f"文件 {filename} 已解析，长度约 {original_length} 字符。核心内容集中于：{', '.join(keywords[:5]) or '主题提取不足'}。"
        points = [f"关键词：{word}" for word in keywords[:6]] or ["建议文档内容更聚焦后再分析。"]
        return summary, points, metrics[:12]
