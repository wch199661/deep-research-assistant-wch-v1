from app.services.query_processor import QueryProcessor


def test_detect_domain_radar() -> None:
    processor = QueryProcessor()
    result = processor.detect_domain("相控阵雷达中的STAP复杂度优化")
    assert result == "radar"


def test_extract_parameters_year_range() -> None:
    processor = QueryProcessor()
    params = processor.extract_parameters("查找2020-2024年间关于MIMO的论文")
    assert "year_range" in params


def test_expand_query_synonyms() -> None:
    processor = QueryProcessor()
    expanded, matched = processor.expand_query("卫星导航定位算法")
    assert "GNSS" in expanded
    assert "卫星导航" in matched
