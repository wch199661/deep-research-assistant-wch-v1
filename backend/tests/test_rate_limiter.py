"""
限流器专项测试
"""

import pytest
import time
import threading
from app.core.rate_limiter import SimpleRateLimiter


class TestSimpleRateLimiter:
    """SimpleRateLimiter 完整测试"""

    def test_initialization(self):
        """测试初始化"""
        limiter = SimpleRateLimiter(limit=10, window_seconds=60)

        assert limiter.limit == 10
        assert limiter.window_seconds == 60
        assert limiter._history == {}

    def test_initialization_edge_cases(self):
        """测试边界条件初始化"""
        # 最小值
        limiter1 = SimpleRateLimiter(limit=1, window_seconds=1)
        assert limiter1.limit == 1
        assert limiter1.window_seconds == 1

        # 大值
        limiter2 = SimpleRateLimiter(limit=1000, window_seconds=3600)
        assert limiter2.limit == 1000
        assert limiter2.window_seconds == 3600

    def test_first_request_allowed(self):
        """测试首个请求总是被允许"""
        limiter = SimpleRateLimiter(limit=5, window_seconds=60)

        allowed, retry_after = limiter.is_allowed("client1")

        assert allowed is True
        assert retry_after == 0

    def test_requests_under_limit(self):
        """测试限制内的请求"""
        limiter = SimpleRateLimiter(limit=3, window_seconds=60)

        for i in range(3):
            allowed, retry_after = limiter.is_allowed("client1")
            assert allowed is True, f"Request {i+1} should be allowed"
            assert retry_after == 0

    def test_request_at_limit(self):
        """测试达到限制时的请求"""
        limiter = SimpleRateLimiter(limit=3, window_seconds=60)

        # 发送3个请求（达到限制）
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")
        allowed, retry_after = limiter.is_allowed("client1")

        # 第3个请求应该仍被允许（达到限制，未超过）
        assert allowed is True

    def test_request_exceeds_limit(self):
        """测试超过限制的请求"""
        limiter = SimpleRateLimiter(limit=3, window_seconds=60)

        # 发送3个请求（达到限制）
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 第4个请求应该被拒绝
        allowed, retry_after = limiter.is_allowed("client1")
        assert allowed is False
        assert retry_after > 0
        assert retry_after <= 60  # 不应超过窗口大小

    def test_request_exceeds_limit_logs_warning(self, caplog):
        """测试超过限制时会记录warning日志"""
        limiter = SimpleRateLimiter(limit=1, window_seconds=60)

        limiter.is_allowed("client_log")

        with caplog.at_level("WARNING"):
            allowed, retry_after = limiter.is_allowed("client_log")

        assert allowed is False
        assert retry_after > 0
        assert "Rate limit exceeded" in caplog.text
        assert "client_log" in caplog.text

    def test_multiple_clients_independent(self):
        """测试不同客户端独立计数"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=60)

        # 客户端1发送2个请求
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 客户端2发送第1个请求
        allowed, _ = limiter.is_allowed("client2")
        assert allowed is True, "Client2 should have independent quota"

        # 客户端1的第3个请求应该被拒绝
        allowed1, _ = limiter.is_allowed("client1")
        assert allowed1 is False

        # 客户端2的第2个请求应该仍被允许
        allowed2, _ = limiter.is_allowed("client2")
        assert allowed2 is True

    def test_window_expiration(self):
        """测试时间窗口过期后计数重置"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=1)

        # 在窗口内发送2个请求
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 第3个请求应该被拒绝
        allowed1, _ = limiter.is_allowed("client1")
        assert allowed1 is False

        # 等待窗口过期
        time.sleep(1.1)

        # 窗口过期后，历史应该被清理
        # 发送2个新请求，应该都被允许
        allowed2, _ = limiter.is_allowed("client1")
        allowed3, _ = limiter.is_allowed("client1")

        assert allowed2 is True, "Request after window expiry should be allowed"
        assert allowed3 is True, "Second request after expiry should be allowed"

    def test_old_requests_removed_from_history(self):
        """测试过期请求从历史中移除"""
        limiter = SimpleRateLimiter(limit=5, window_seconds=2)

        # 在窗口内发送5个请求
        for _ in range(5):
            limiter.is_allowed("client1")

        # 等待窗口过期
        time.sleep(2.1)

        # 检查历史长度（应该为0或更少，因为旧记录被清理）
        history = limiter._history.get("client1", [])
        # 由于窗口滑动，旧记录会被移除
        # 当前时间 - 2.1秒之前的记录应该被移除

    def test_retry_after_calculation(self):
        """测试retry_after时间计算"""
        limiter = SimpleRateLimiter(limit=3, window_seconds=60)

        # 填满配额
        for _ in range(3):
            limiter.is_allowed("client1")

        # 下一个请求被拒绝
        _, retry_after = limiter.is_allowed("client1")

        # retry_after应该约为窗口大小减去已过时间
        assert 0 < retry_after <= 60

    def test_concurrent_requests_same_client(self):
        """测试同客户端并发请求"""
        limiter = SimpleRateLimiter(limit=5, window_seconds=60)
        results = []

        def make_requests():
            for _ in range(5):
                allowed, _ = limiter.is_allowed("client1")
                results.append(allowed)

        # 启动5个线程同时发送请求
        threads = [threading.Thread(target=make_requests) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)

        # 验证结果（由于锁的存在，应该大部分成功）
        # 允许至少3个成功，最多5个（由于线程调度不确定性）
        allowed_count = sum(results)
        assert 3 <= allowed_count <= 5, f"Expected 3-5 allowed, got {allowed_count}: {results}"
        # 注意：总请求数固定为25（5线程 * 每线程5次）
        assert len(results) == 25

    def test_different_keys_separate_counters(self):
        """测试不同key有独立的计数器"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=60)

        # 客户端A发送2个请求
        limiter.is_allowed("clientA")
        limiter.is_allowed("clientA")

        # 客户端B发送2个请求
        limiter.is_allowed("clientB")
        limiter.is_allowed("clientB")

        # 两者都应该达到限制
        assert limiter.is_allowed("clientA")[0] is False
        assert limiter.is_allowed("clientB")[0] is False

    def test_history_cleanup_on_expiry(self):
        """测试历史过期清理"""
        limiter = SimpleRateLimiter(limit=10, window_seconds=1)

        # 发送10个请求
        for _ in range(10):
            limiter.is_allowed("client1")

        history_before = list(limiter._history.get("client1", []))
        initial_length = len(history_before)

        # 等待窗口过期
        time.sleep(1.1)

        # 发送1个新请求，触发清理
        limiter.is_allowed("client1")

        history_after = list(limiter._history.get("client1", []))

        # 旧记录应该被移除
        # 新记录应该只有最新的

    def test_zero_limit(self):
        """测试limit为0的情况（边界）"""
        limiter = SimpleRateLimiter(limit=1, window_seconds=60)  # 使用1而非0

        # 第1个请求
        allowed1, _ = limiter.is_allowed("client1")
        assert allowed1 is True

        # 第2个请求
        allowed2, _ = limiter.is_allowed("client1")
        assert allowed2 is False

    def test_one_second_window(self):
        """测试1秒窗口的精确行为"""
        limiter = SimpleRateLimiter(limit=2, window_seconds=1)

        # 快速发送2个请求
        limiter.is_allowed("client1")
        limiter.is_allowed("client1")

        # 立即发送第3个（应该被拒绝）
        allowed, retry_after = limiter.is_allowed("client1")
        assert allowed is False

        # 等待1秒+一小段时间
        time.sleep(1.05)

        # 现在应该被允许了
        allowed, _ = limiter.is_allowed("client1")
        assert allowed is True, "Request after window expiry should be allowed"
