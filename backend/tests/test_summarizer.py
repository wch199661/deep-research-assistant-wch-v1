from app.models.schemas import SearchMode, SourceItem
from app.services.summarizer import Summarizer


def test_build_summary_non_empty() -> None:
    summarizer = Summarizer()
    sources = [
        SourceItem(
            title="Sample Paper",
            authors=["A"],
            year=2024,
            venue="arXiv",
            url="http://example.com",
            citation_count=None,
            relevance_score=0.9,
            summary="This paper studies robust beamforming.",
        )
    ]
    summary = summarizer.build_summary("波束形成", "radar", sources, SearchMode.fast)
    assert "波束形成" in summary


def test_document_summary_metrics() -> None:
    summarizer = Summarizer()
    summary, points, metrics = summarizer.summarize_document("SNR > 10 dB at 3.5 GHz", "a.txt")
    assert summary
    assert points
    assert any("GHz" in m or "dB" in m for m in metrics)
