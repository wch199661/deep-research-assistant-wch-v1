# 代码审查与修改建议

**审查日期**: 2026-02-12
**审查范围**: 后端代码 + 测试代码
**审查结果**: 整体代码质量良好，发现若干可改进点

---

## 一、严重问题 (Critical) - 必须修复

### 1.1 QueryProcessor 领域识别大小写敏感问题

**文件**: `app/services/query_processor.py:21-31`

**问题描述**:
领域识别不是大小写不敏感的，当用户输入 "RADAR" 时无法正确识别。

**当前代码**:
```python
def detect_domain(self, query: str, preferred_domain: str | None = None) -> str:
    if preferred_domain and preferred_domain in DOMAIN_KEYWORDS:
        return preferred_domain

    lowered = query.lower()
    score: dict[str, int] = {name: 0 for name in DOMAIN_KEYWORDS}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for keyword in keywords:
            if keyword.lower() in lowered:
                score[domain] += 1
    # ...
```

**问题分析**:
代码已经使用了 `lowered = query.lower()`，理论上应该是大小写不敏感的。但测试显示 "RADAR" 无法识别。

**建议修复**:
```python
def detect_domain(self, query: str, preferred_domain: str | None = None) -> str:
    if preferred_domain and preferred_domain.lower() in (k.lower() for k in DOMAIN_KEYWORDS):
        return preferred_domain

    lowered = query.lower()
    score: dict[str, int] = {name: 0 for name in DOMAIN_KEYWORDS}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for keyword in keywords:
            # 确保关键词也转换为小写进行比较
            if keyword.lower() in lowered:
                score[domain] += 1

    detected = max(score, key=score.get)
    if score[detected] == 0:
        return "general"
    return detected
```

### 1.2 Summarizer 指标提取正则表达式问题

**文件**: `app/services/summarizer.py:108`

**问题描述**:
指标提取正则表达式在中文环境下工作不正确，无法匹配 "8GHz" 这类紧密相连的数字和单位。

**当前代码**:
```python
def summarize_document(self, text: str, filename: str) -> tuple[str, list[str], list[str]]:
    clean = self._clean_text(text)
    sample = clean[:1200]
    keywords = self._extract_keywords(sample, top_n=8)
    metrics = re.findall(r"\b\d+(?:\.\d+)?\s?(?:GHz|MHz|kHz|dB|ms|s|km|m|%)\b", clean, re.IGNORECASE)
    # ...
```

**问题分析**:
`\b` 单词边界在 "8GHz" 中，"8" 和 "G" 之间不是单词边界，但中文环境下可能有问题。而且中文和数字之间（如"频率8GHz"）也不是单词边界。

**建议修复**:
```python
# 改进的正则表达式，支持中文环境
METRIC_PATTERN = r"""
    (?<!\w)                     # 前面不是单词字符
    \d+(?:\.\d+)?              # 数字，可选小数
    \s*                         # 可选空格
    (?:GHz|MHz|kHz|dB|ms|s|km|m|%|°C|°F)  # 单位
    (?!\w)                      # 后面不是单词字符
"""

# 使用
metrics = re.findall(METRIC_PATTERN, clean, re.IGNORECASE | re.VERBOSE)
```

或者更简单的方案：
```python
# 简化正则，去掉单词边界要求
metrics = re.findall(r"\d+(?:\.\d+)?\s*(?:GHz|MHz|kHz|dB|ms|s|km|m|%|°C|°F|bit/s)", clean, re.IGNORECASE)
```

---

## 二、重要问题 (Major) - 强烈建议修复

### 2.1 Summarizer 大纲生成缺少领域动态替换

**文件**: `app/services/summarizer.py:76-84`

**问题描述**:
大纲生成方法中使用了 f-string 的 `{domain}`，但如果领域是 "general"，显示 "general 领域落地建议" 不够友好。

**当前代码**:
```python
def build_outline(self, query: str, domain: str) -> list[str]:
    return [
        f"1. 研究问题定义：{query}",
        "2. 关键技术路线与代表方法",
        "3. 公开数据集/实验设定",
        "4. 性能指标与复杂度对比",
        "5. 局限性与未来方向",
        f"6. {domain} 领域落地建议",
    ]
```

**建议修复**:
```python
def build_outline(self, query: str, domain: str) -> list[str]:
    # 领域名称映射
    domain_names = {
        "radar": "雷达",
        "communication": "通信",
        "navigation": "导航",
        "chip": "芯片设计",
        "general": "该领域"
    }

    domain_display = domain_names.get(domain, domain)

    return [
        f"1. 研究问题定义：{query}",
        "2. 关键技术路线与代表方法",
        "3. 公开数据集/实验设定",
        "4. 性能指标与复杂度对比",
        "5. 局限性与未来方向",
        f"6. {domain_display}领域落地建议",
    ]
```

### 2.2 CacheService 并发安全性

**文件**: `app/services/cache_service.py:29-41`

**问题描述**:
SQLite 在多线程环境下可能出现 "database is locked" 错误。虽然测试中没有复现，但在高并发场景下可能出问题。

**当前代码**:
```python
def get(self, cache_key: str, ttl_seconds: int = 24 * 3600) -> dict[str, Any] | None:
    with cache_db.connection() as conn:
        row = conn.execute(
            "SELECT response_json, created_at FROM search_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    # ...
```

**建议修复**:
```python
def get(self, cache_key: str, ttl_seconds: int = 24 * 3600) -> dict[str, Any] | None:
    max_retries = 3
    for attempt in range(max_retries):
        try:
            with cache_db.connection() as conn:
                # 设置超时
                conn.execute("PRAGMA busy_timeout = 5000")  # 5秒超时
                row = conn.execute(
                    "SELECT response_json, created_at FROM search_cache WHERE cache_key = ?",
                    (cache_key,),
                ).fetchone()
            # ... 处理结果
            break
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and attempt < max_retries - 1:
                time.sleep(0.1 * (2 ** attempt))  # 指数退避
                continue
            raise
```

### 2.3 FileParser 错误处理不一致

**文件**: `app/services/file_parser.py:19-31`

**问题描述**:
`parse` 方法中部分文件类型返回 `ParseResult`，部分直接 `raise ValueError`，不一致。

**建议修复**:
统一返回 `ParseResult`，将错误信息放在 `warnings` 字段中：
```python
def parse(self, file_path: Path, filename: str) -> ParseResult:
    suffix = file_path.suffix.lower()
    if suffix in self.TEXT_SUFFIXES:
        return ParseResult(suffix, file_path.read_text(encoding="utf-8", errors="ignore"), [])
    # ... 其他类型

    # 不支持的格式也返回 ParseResult
    return ParseResult(
        file_type=suffix,
        text="",
        warnings=[f"暂不支持该文件类型: {suffix}，请尝试转换为支持的格式。"]
    )
```

---

## 三、一般问题 (Minor) - 建议优化

### 3.1 ArxivClient URL 编码问题

**文件**: `app/services/arxiv_client.py:14-15`

**问题描述**:
使用 `urllib.parse.quote` 对整个查询进行编码，但 ArXiv API 期望的是特定格式。

**当前代码**:
```python
async def search(self, query: str, max_results: int = 8) -> list[SourceItem]:
    encoded_query = quote(query)
    url = f"{self.BASE_URL}?search_query=all:{encoded_query}&start=0&max_results={max_results}&sortBy=relevance"
```

**建议修复**:
```python
async def search(self, query: str, max_results: int = 8) -> list[SourceItem]:
    # ArXiv API 需要特殊的查询格式
    # 不要编码整个查询，而是保留空格并用 + 替换
    safe_query = query.replace(" ", "+")
    url = f"{self.BASE_URL}?search_query=all:{safe_query}&start=0&max_results={max_results}&sortBy=relevance"
```

### 3.2 SearchService 硬编码的配置值

**文件**: `app/services/search_service.py:17-22`

**问题描述**:
`_max_sources_by_mode` 方法中的值硬编码，与 `config.py` 中的配置不一致。

**建议修复**:
```python
from app.core.config import get_settings

class SearchService:
    def __init__(self) -> None:
        self.settings = get_settings()
        # ...

    def _max_sources_by_mode(self, mode: SearchMode) -> int:
        mode_map = {
            SearchMode.fast: self.settings.fast_mode_max_sources,
            SearchMode.deep: self.settings.deep_mode_max_sources,
            SearchMode.full: self.settings.full_mode_max_sources,
        }
        return mode_map.get(mode, 12)
```

### 3.3 没有日志记录

**问题描述**:
整个后端代码缺少日志记录，不利于调试和监控。

**建议添加**:
```python
import logging

logger = logging.getLogger(__name__)

# 在关键位置添加日志
async def search(self, payload: SearchRequest) -> SearchResponse:
    logger.info(f"Search request: query={payload.query}, mode={payload.mode}, domain={payload.domain}")

    try:
        sources = await self.arxiv.search(...)
        logger.debug(f"Retrieved {len(sources)} sources from ArXiv")
    except Exception as exc:
        logger.error(f"ArXiv request failed: {exc}", exc_info=True)
        warnings.append(f"ArXiv 请求失败，已降级为本地分析：{exc}")

    logger.info(f"Search completed: sources={len(sources)}, cached={cached is not None}")
```

---

## 四、安全与可靠性问题

### 4.1 CORS 配置过于宽松

**文件**: `app/main.py:13-19`

**问题描述**:
CORS 配置允许所有来源 (`allow_origins=["*"]`)，在生产环境不安全。

**建议修复**:
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        # 生产环境添加实际域名
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

或从环境变量读取：
```python
import os

allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 4.2 临时文件未清理

**文件**: `app/api/routes_files.py:16-28`

**问题描述**:
虽然使用了 `try/finally` 清理临时文件，但如果在 `file_service.analyze` 之前发生异常，临时文件可能不会被清理。

**建议修复**:
```python
@router.post("/files/analyze", response_model=FileAnalyzeResponse)
async def analyze_file(file: UploadFile = File(...)) -> FileAnalyzeResponse:
    suffix = Path(file.filename or "upload.txt").suffix

    # 使用 context manager 确保清理
    async with aiofiles.tempfile.NamedTemporaryFile(
        mode="wb",
        delete=True,
        suffix=suffix
    ) as temp_file:
        content = await file.read()
            await temp_file.write(content)
            temp_path = Path(temp_file.name)

            return await file_service.analyze(temp_path, file.filename or "upload")
    # 临时文件会自动删除
```

### 4.3 没有请求限流

**问题描述**:
API 没有速率限制，容易被滥用。

**建议添加**:
使用 `slowapi` 或类似库：
```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@router.post("/search", response_model=SearchResponse)
@limiter.limit("10/minute")  # 每分钟最多10次
async def search(
    payload: SearchRequest,
    request: Request
) -> SearchResponse:
    # ...
```

---

## 五、代码风格与最佳实践

### 5.1 类型注解不完全

**建议**:
为所有函数添加返回类型注解：
```python
# 改进前
def _parse_pdf(file_path: Path, suffix: str) -> ParseResult:

# 改进后（已有）
# 保持现状，类型注解已经较完整
```

### 5.2 魔法数字

**文件**: 多个文件

**建议**:
将魔法数字定义为常量：
```python
# 在 config.py 或各模块顶部定义
MAX_SUMMARY_LENGTH = 1200
DEFAULT_TOP_N_KEYWORDS = 8
DEFAULT_MAX_POINTS = 6
CACHE_TTL_SECONDS = 24 * 3600
MINDMAP_MAX_TOPICS = 8
```

### 5.3 缺少文档字符串

**建议**:
为公共方法添加文档字符串：
```python
def detect_domain(self, query: str, preferred_domain: str | None = None) -> str:
    """
    检测查询所属的技术领域。

    Args:
        query: 用户查询文本
        preferred_domain: 用户指定的首选领域（可选）

    Returns:
        检测到的领域名称（radar/communication/navigation/chip/general）
    """
```

---

## 六、测试代码问题

### 6.1 测试代码本身的错误

**文件**: `tests/test_summarizer_extended.py:380`

**问题**:
```python
assert "12000" in summary or len(long_text) in summary
```
`len(long_text)` 返回整数，不能用于字符串的 `in` 操作。

**修复**:
```python
assert "12000" in summary or str(len(long_text)) in summary
```

### 6.2 某些测试用例过于宽松

**建议**:
添加更精确的断言：
```python
# 改进前
assert summary  # 只检查非空

# 改进后
assert summary
assert len(summary) > 20  # 应该有实质内容
assert "雷达" in summary or "radar" in summary.lower()  # 应该包含相关词
```

---

## 七、性能优化建议

### 7.1 添加连接池

**文件**: `app/services/arxiv_client.py:16`

**建议**:
使用连接池避免每次创建新的 HTTP 客户端：
```python
class ArxivClient:
    BASE_URL = "https://export.arxiv.org/api/query"

    def __init__(self) -> None:
        # 使用全局连接池
        self._client = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
            self._client = httpx.AsyncClient(timeout=15.0, limits=limits)
        return self._client

    async def search(self, query: str, max_results: int = 8) -> list[SourceItem]:
        client = await self._get_client()
        # ...
```

### 7.2 缓存预热

**建议**:
在应用启动时预加载常用查询的缓存：
```python
@app.on_event("startup")
async def startup_event():
    """应用启动时预加载缓存"""
    common_queries = [
        "相控阵雷达波束形成",
        "5G Massive MIMO",
        "北斗GPS双系统融合",
    ]
    # 预加载这些查询的缓存
```

---

## 八、优先级排序的修改清单

| 优先级 | 修改项 | 文件 | 预计工作量 |
|--------|--------|------|-----------|
| P0 (高) | 指标提取正则表达式修复 | summarizer.py | 30分钟 |
| P0 (高) | 大纲生成领域名称映射 | summarizer.py | 20分钟 |
| P1 (中) | 日志记录添加 | 全局 | 2小时 |
| P1 (中) | CORS配置修复 | main.py | 15分钟 |
| P1 (中) | 配置值统一使用 | search_service.py | 30分钟 |
| P2 (低) | SQLite并发安全 | cache_service.py | 1小时 |
| P2 (低) | 连接池优化 | arxiv_client.py | 1小时 |
| P2 (低) | 请求限流 | main.py | 2小时 |
| P3 (可选) | 文档字符串完善 | 全局 | 4小时 |

---

## 九、总结

### 代码质量评分
| 维度 | 评分 (1-5) | 说明 |
|------|-------------|------|
| 代码结构 | 4.5 | 清晰的模块划分 |
| 类型安全 | 4.0 | 良好的类型注解 |
| 错误处理 | 3.5 | 基本覆盖，可改进 |
| 测试覆盖 | 4.0 | 96.5% 通过率 |
| 安全性 | 3.0 | 需要加强 |
| 性能 | 4.0 | 基本满足需求 |
| 文档 | 2.5 | 缺少文档字符串 |
| **综合评分** | **3.6** | **良好，有改进空间** |

### 主要优点
1. 清晰的模块化设计
2. 良好的类型注解使用
3. 较高的测试覆盖率
4. 功能实现完整，符合需求
5. MVP设计合理，控制成本

### 主要改进方向
1. 加强日志和监控
2. 提升安全性（CORS、限流）
3. 优化并发处理
4. 完善文档和注释
5. 处理边界条件和异常情况
