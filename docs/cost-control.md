# 低 Token 成本策略

## 默认策略

1. 默认不调用 LLM，仅用“检索 + 规则化摘要”。
2. 采用 `SearchMode` 做不同计算预算：
   - `fast`: 最少来源，最小上下文；
   - `deep`: 中等来源与上下文；
   - `full`: 更完整但仍有上限。
3. 使用 SQLite 结果缓存，减少重复查询成本。

## 当前实现点

- 缓存位置：`backend/cache.db`（可通过环境变量调整）
- 缓存键：query+mode+domain+time_range+history 组合哈希
- Token估算：按字符粗估输入 token，并给出输出预算值
- ArXiv异常降级：检索失败不崩溃，返回本地分析并提示 warnings

## 后续可选增强（按性价比排序）

1. 增加 Redis 缓存层（命中率提升）。
2. 增加 rerank（只在 deep/full 开启）。
3. 增加 LLM 可选调用（`ENABLE_LLM=true` 时开启）。
4. 对来源摘要做离线预处理，减少实时上下文拼接。
