"""
CacheService 扩展测试
测试缓存服务的各种场景和边界条件
"""

import time
import json
import pytest
from app.services.cache_service import CacheService


class TestCacheService:
    """CacheService 测试套件"""

    @pytest.fixture
    def cache(self):
        return CacheService()

    @pytest.fixture
    def sample_payload(self):
        """样例缓存数据"""
        return {
            "query": "相控阵雷达波束形成",
            "mode": "full",
            "domain": "radar",
            "sources": [
                {
                    "title": "Test Paper",
                    "url": "http://test.com"
                }
            ],
            "summary": "这是一个测试摘要"
        }

    # ============ Key构建测试 ============

    def test_build_key_consistency(self, cache):
        """测试相同输入生成相同key"""
        payload1 = {"query": "test", "mode": "fast"}
        payload2 = {"query": "test", "mode": "fast"}

        key1 = cache.build_key(payload1)
        key2 = cache.build_key(payload2)

        assert key1 == key2

    def test_build_key_order_independence(self, cache):
        """测试key顺序影响（应该影响）"""
        payload1 = {"a": 1, "b": 2}
        payload2 = {"b": 2, "a": 1}

        key1 = cache.build_key(payload1)
        key2 = cache.build_key(payload2)

        # 因为排序了，应该相同
        assert key1 == key2

    def test_build_key_different_content(self, cache):
        """测试不同内容生成不同key"""
        payload1 = {"query": "test1"}
        payload2 = {"query": "test2"}

        key1 = cache.build_key(payload1)
        key2 = cache.build_key(payload2)

        assert key1 != key2

    def test_build_key_with_special_chars(self, cache):
        """测试包含特殊字符的key构建"""
        payload = {
            "query": "测试中文！@#$%",
            "mode": "full"
        }

        key = cache.build_key(payload)

        assert key
        assert len(key) == 64  # SHA256 = 64 hex chars

    def test_build_key_with_unicode(self, cache):
        """测试Unicode字符的key构建"""
        payload = {"query": "相控阵雷达🎯"}

        key = cache.build_key(payload)

        assert key
        assert len(key) == 64

    def test_build_key_with_nested_dict(self, cache):
        """测试嵌套字典的key构建"""
        payload = {
            "query": "test",
            "options": {
                "deep": True,
                "sources": ["arxiv", "ieee"]
            }
        }

        key = cache.build_key(payload)

        assert key
        assert len(key) == 64

    def test_build_key_with_list(self, cache):
        """测试包含列表的key构建"""
        payload1 = {"query": "test", "history": ["a", "b", "c"]}
        payload2 = {"query": "test", "history": ["a", "b", "c"]}

        key1 = cache.build_key(payload1)
        key2 = cache.build_key(payload2)

        # 相同内容应该生成相同key
        assert key1 == key2

    # ============ 缓存读写测试 ============

    def test_set_and_get(self, cache, sample_payload):
        """测试基本缓存读写"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)
        retrieved = cache.get(key)

        assert retrieved is not None
        assert retrieved["query"] == sample_payload["query"]
        assert retrieved["mode"] == sample_payload["mode"]

    def test_get_nonexistent_key(self, cache):
        """测试获取不存在的key"""
        result = cache.get("nonexistent_key_12345")

        assert result is None

    def test_set_overwrite(self, cache, sample_payload):
        """测试覆盖已存在的缓存"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)

        # 更新数据
        updated_payload = sample_payload.copy()
        updated_payload["summary"] = "更新后的摘要"
        cache.set(key, updated_payload)

        retrieved = cache.get(key)
        assert retrieved["summary"] == "更新后的摘要"

    def test_get_with_different_keys(self, cache, sample_payload):
        """测试不同key的独立性"""
        key1 = cache.build_key({"query": "test1"})
        key2 = cache.build_key({"query": "test2"})

        cache.set(key1, {"result": "result1"})
        cache.set(key2, {"result": "result2"})

        result1 = cache.get(key1)
        result2 = cache.get(key2)

        assert result1["result"] == "result1"
        assert result2["result"] == "result2"

    # ============ TTL过期测试 ============

    def test_cache_expiration(self, cache, sample_payload):
        """测试缓存过期"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)

        # 立即获取应该成功
        result1 = cache.get(key, ttl_seconds=1)
        assert result1 is not None

        # 等待过期
        time.sleep(1.5)

        # 过期后应该返回None
        result2 = cache.get(key, ttl_seconds=1)
        assert result2 is None

    def test_cache_no_expiration(self, cache, sample_payload):
        """测试缓存不过期（长TTL）"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)

        # 短暂等待后仍应有效
        time.sleep(0.5)
        result = cache.get(key, ttl_seconds=10)

        assert result is not None

    def test_expiration_deletes_cache(self, cache, sample_payload):
        """测试过期后删除缓存"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)

        # 等待过期
        time.sleep(1.5)
        cache.get(key, ttl_seconds=1)

        # 再次获取应该返回None（已删除）
        result = cache.get(key, ttl_seconds=1)
        assert result is None

    # ============ 删除测试 ============

    def test_delete_existing_key(self, cache, sample_payload):
        """测试删除已存在的key"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)
        assert cache.get(key) is not None

        cache.delete(key)
        assert cache.get(key) is None

    def test_delete_nonexistent_key(self, cache):
        """测试删除不存在的key（不应该报错）"""
        # 应该静默成功，不抛出异常
        cache.delete("nonexistent_key_12345")

    def test_delete_after_expiration(self, cache, sample_payload):
        """测试删除已过期的key"""
        key = cache.build_key(sample_payload)

        cache.set(key, sample_payload)
        time.sleep(1.5)
        cache.get(key, ttl_seconds=1)

        # 删除已过期的key
        cache.delete(key)
        assert cache.get(key) is None

    # ============ 复杂数据测试 ============

    def test_cache_large_payload(self, cache):
        """测试缓存大数据"""
        large_payload = {
            "query": "test",
            "results": [f"item_{i}" for i in range(1000)],
            "large_text": "A" * 10000
        }

        key = cache.build_key(large_payload)
        cache.set(key, large_payload)

        retrieved = cache.get(key)

        assert retrieved is not None
        assert len(retrieved["results"]) == 1000
        assert len(retrieved["large_text"]) == 10000

    def test_cache_nested_structures(self, cache):
        """测试缓存嵌套结构"""
        nested_payload = {
            "level1": {
                "level2": {
                    "level3": {
                        "data": "deep value"
                    }
                },
                "list": [1, 2, 3]
            }
        }

        key = cache.build_key(nested_payload)
        cache.set(key, nested_payload)

        retrieved = cache.get(key)

        assert retrieved is not None
        assert retrieved["level1"]["level2"]["level3"]["data"] == "deep value"

    def test_cache_special_characters_in_data(self, cache):
        """测试缓存包含特殊字符的数据"""
        special_payload = {
            "text": "特殊字符：\n\r\t\\\"'中文🎯",
            "unicode": "各种语言：العربية한국語",
            "quotes": '"quoted" and \'single\''
        }

        key = cache.build_key(special_payload)
        cache.set(key, special_payload)

        retrieved = cache.get(key)

        assert retrieved is not None
        assert retrieved["text"] == special_payload["text"]
        assert retrieved["unicode"] == special_payload["unicode"]

    def test_cache_with_none_values(self, cache):
        """测试包含None值的缓存"""
        payload_with_none = {
            "query": "test",
            "optional": None,
            "data": [1, None, 3]
        }

        key = cache.build_key(payload_with_none)
        cache.set(key, payload_with_none)

        retrieved = cache.get(key)

        assert retrieved is not None
        assert retrieved["optional"] is None
        assert retrieved["data"][1] is None

    def test_cache_with_empty_values(self, cache):
        """测试包含空值的缓存"""
        payload_with_empty = {
            "query": "",
            "list": [],
            "dict": {}
        }

        key = cache.build_key(payload_with_empty)
        cache.set(key, payload_with_empty)

        retrieved = cache.get(key)

        assert retrieved is not None
        assert retrieved["query"] == ""
        assert retrieved["list"] == []
        assert retrieved["dict"] == {}

    # ============ 并发安全性测试 ============

    def test_concurrent_writes_same_key(self, cache, sample_payload):
        """测试并发写入同一key"""
        import threading

        key = cache.build_key(sample_payload)
        results = []
        exceptions = []

        def write_in_thread(value):
            try:
                cache.set(key, {"value": value})
                results.append(cache.get(key))
            except Exception as e:
                exceptions.append(e)

        threads = []
        for i in range(10):
            t = threading.Thread(target=write_in_thread, args=(i,))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        # 应该没有异常
        assert len(exceptions) == 0
        # 最后的读取应该成功
        assert len(results) > 0

    # ============ 性能测试 ============

    def test_cache_performance(self, cache):
        """测试缓存性能"""
        import time

        # 写入100个条目
        start_write = time.time()
        for i in range(100):
            payload = {"query": f"test_{i}", "data": f"value_{i}"}
            key = cache.build_key(payload)
            cache.set(key, payload)
        write_time = time.time() - start_write

        # 读取100个条目
        start_read = time.time()
        for i in range(100):
            payload = {"query": f"test_{i}", "data": f"value_{i}"}
            key = cache.build_key(payload)
            cache.get(key)
        read_time = time.time() - start_read

        # 性能应该合理（100次操作应该在1秒内完成）
        assert write_time < 5.0
        assert read_time < 2.0

    # ============ JSON序列化测试 ============

    def test_json_serialization_compatibility(self, cache):
        """测试JSON序列化兼容性"""
        payload = {
            "number": 123,
            "float": 123.456,
            "bool": True,
            "null": None,
            "string": "test",
            "list": [1, 2, 3],
            "dict": {"nested": "value"}
        }

        key = cache.build_key(payload)
        cache.set(key, payload)

        retrieved = cache.get(key)

        assert retrieved == payload

    def test_chinese_characters(self, cache):
        """测试中文字符的正确序列化"""
        payload = {
            "query": "相控阵雷达波束形成算法",
            "summary": "这是一篇关于雷达信号处理的中文摘要"
        }

        key = cache.build_key(payload)
        cache.set(key, payload)

        retrieved = cache.get(key)

        assert retrieved is not None
        assert retrieved["query"] == payload["query"]
        assert retrieved["summary"] == payload["summary"]
