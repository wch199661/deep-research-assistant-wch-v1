import os
import tempfile
from pathlib import Path

os.environ['CACHE_DB_PATH'] = str(Path(tempfile.gettempdir()) / 'dr_review_cache_test.db')

from app.services.query_processor import QueryProcessor
from app.services.summarizer import Summarizer
from app.core.rate_limiter import SimpleRateLimiter


def test_detect_domain_uppercase_english() -> None:
    processor = QueryProcessor()
    assert processor.detect_domain('RADAR beamforming and CFAR') == 'radar'


def test_detect_domain_preferred_alias_uppercase() -> None:
    processor = QueryProcessor()
    assert processor.detect_domain('anything', preferred_domain='RADAR') == 'radar'


def test_metric_extract_compact_units_chinese_context() -> None:
    summarizer = Summarizer()
    _, _, metrics = summarizer.summarize_document('频率8GHz，SNR12dB，吞吐率100Mbps，温度25°C', 'a.txt')
    assert any('8GHz' in m for m in metrics)
    assert any('12dB' in m for m in metrics)
    assert any('100Mbps' in m for m in metrics)
    assert any('25°C' in m for m in metrics)


def test_outline_domain_display_general() -> None:
    summarizer = Summarizer()
    outline = summarizer.build_outline('test', 'general')
    assert outline[-1].startswith('6. 该领域')


def test_rate_limiter_basic() -> None:
    limiter = SimpleRateLimiter(limit=2, window_seconds=60)
    assert limiter.is_allowed('u1')[0] is True
    assert limiter.is_allowed('u1')[0] is True
    blocked, retry_after = limiter.is_allowed('u1')
    assert blocked is False
    assert retry_after >= 1
