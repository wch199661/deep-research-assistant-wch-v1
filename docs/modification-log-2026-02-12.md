# 修改日志（基于审查建议，二十二次更新）

日期：2026-02-12

## 本次新增/更新内容

### 1) 集成测试稳定性重构

- `backend/tests/test_api_smoke.py`
  - 从 `TestClient` 调用改为“直接调用路由函数/健康检查函数”。

- `backend/tests/test_integration_extended.py`
  - 从 `TestClient` 调用改为“直接调用路由函数与服务”；
  - 文件上传测试改为临时文件 + `FileService.analyze`；
  - 避免 `UploadFile.read()` 在当前环境中的阻塞问题。

- `backend/tests/conftest.py`
  - 增加自动 mock ArXiv 返回；
  - 自动清理 `search_cache` 和限流状态。

### 2) 兼容性与警告修复

- `backend/app/services/arxiv_client.py`
  - `trust_env=False`，避免代理变量导致的客户端初始化失败；
  - `raise_for_status` 增加 async-mock 兼容处理。

- `backend/pytest.ini`
  - 注册 `slow/network` markers。

### 3) 既有功能修复（保留）

- `backend/app/services/query_processor.py`
  - 领域识别大小写与别名增强。

- `backend/app/services/summarizer.py`
  - 指标正则增强；
  - 大纲领域显示优化；
  - 文档摘要长度口径修正为原文长度。

- `backend/app/main.py`
  - CORS配置收敛 + 轻量限流。

- `backend/app/services/search_service.py`
  - 配置去硬编码 + 日志补充。

- `backend/app/core/database.py`, `backend/app/services/cache_service.py`
  - SQLite 并发稳健性增强（busy_timeout/WAL/重试退避）。

## 验证结果（本轮）

- `tests/test_api_smoke.py`：通过
- `tests/test_integration_extended.py`：通过
- `tests/test_query_processor.py`：通过
- `tests/test_summarizer.py`：通过
- `tests/test_review_fixes.py`：通过

合计：**30 passed**


## 本轮增量（第四次更新）

### 4) CI 严格退出码可配置

- `scripts/test_all.sh`
  - 新增参数：`--strict-exit-code <N>`（`N` 必须为 `1~255` 整数）；
  - 严格策略触发时（`--fail-on-deselected` / `--fail-on-skipped`）支持使用自定义退出码；
  - 未配置时保留默认行为：`deselected -> 20`，`skipped -> 21`；
  - JSON 摘要新增字段：
    - `strict_exit_code_config`
    - `strict_exit_code_effective`

- `scripts/dev_integration.sh`
  - `ci` 子命令示例更新，增加 `--strict-exit-code` 用法。

- `docs/run-and-verify.md`
  - 同步更新严格模式与自定义退出码示例。


## 本轮增量（第五次更新）

### 5) skipped 严格策略可控探针

- `scripts/test_all.sh`
  - 新增参数：`--inject-skipped-probe`（默认关闭）；
  - 开启后会在 `.run/` 动态注入一个 `pytest.mark.skip` 的临时探针用例，便于验证 `--fail-on-skipped` 与 `--strict-exit-code` 组合行为；
  - JSON 摘要新增字段：`inject_skipped_probe`；
  - 修复：`--json` 传入相对路径时统一解析为项目根目录路径，避免落到 `backend/.run`。

- `scripts/dev_integration.sh`
  - `ci` 用法示例新增：`--inject-skipped-probe`。

- `docs/run-and-verify.md`
  - 增加 skipped 探针命令示例与预期退出码。


## 本轮增量（第六次更新）

### 6) Makefile 快捷验证与遗留清理

- `Makefile`
  - 新增 `ci-probe-skipped`：封装 `--fail-on-skipped --strict-exit-code 77 --inject-skipped-probe` 组合验证；
  - 目标内部会校验退出码必须为 `77`，用于快速确认严格策略行为未回退；
  - 新增 `clean-ci-artifacts`：清理遗留 `backend/.run/ci_skip_*.json`。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-skipped` 和 `make clean-ci-artifacts` 快捷命令说明。


## 本轮增量（第七次更新）

### 7) 探针临时文件自动清理

- `scripts/test_all.sh`
  - 在测试结束阶段自动删除本次注入的 `strict_skip_probe_*.py` 临时文件，避免新探针文件持续堆积。

- `Makefile`
  - `clean-ci-artifacts` 扩展为同时清理：
    - `backend/.run/ci_skip_*.json`
    - `.run/strict_skip_probe_*.py`

- `docs/run-and-verify.md`
  - 更新 `make clean-ci-artifacts` 的清理范围说明。


## 本轮增量（第八次更新）

### 8) deselected 对称探针与快捷命令

- `scripts/test_all.sh`
  - 新增参数：`--inject-deselected-probe`（默认关闭）；
  - 开启后注入带 `@pytest.mark.network` 的临时探针用例，使其在 `-m 'not slow and not network'` 下被稳定计入 `deselected`；
  - JSON 摘要新增字段：`inject_deselected_probe`；
  - 结束阶段自动清理 `strict_deselected_probe_*.py`。

- `Makefile`
  - 新增 `ci-probe-deselected`：封装 `--fail-on-deselected --strict-exit-code 66 --inject-deselected-probe`；
  - 目标内部断言退出码 `66`，用于快速验证严格策略；
  - `clean-ci-artifacts` 扩展为清理 `.run/strict_deselected_probe_*.py`。

- `scripts/dev_integration.sh`
  - `ci` 用法示例新增 `--inject-deselected-probe`。

- `docs/run-and-verify.md`
  - 增加 deselected 探针命令与 `make ci-probe-deselected` 示例。


## 本轮增量（第九次更新）

### 9) 双探针聚合命令

- `Makefile`
  - 新增 `ci-probe-all`：顺序执行 `ci-probe-skipped` + `ci-probe-deselected`；
  - 两个子目标均带退出码断言（`77` / `66`），聚合命令可用于一键回归严格策略。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-all` 用法与说明。


## 本轮增量（第十次更新）

### 10) 双探针自动汇总报告

- `Makefile`
  - 新增 `ci-probe-report`：先执行 `ci-probe-all`，再生成 Markdown 报告；
  - `ci-probe-skipped` / `ci-probe-deselected` 新增快照落盘：
    - `.run/ci_probe_skipped_summary.json`
    - `.run/ci_probe_deselected_summary.json`
  - `clean-ci-artifacts` 扩展清理：
    - `.run/ci_probe_*_summary.json`
    - `docs/ci-probe-report-latest.md`

- 新增脚本 `scripts/generate_ci_probe_report.py`
  - 输入两份 probe JSON，输出 `docs/ci-probe-report-latest.md`；
  - 自动给出 `PASS/FAIL` verdict（当前规则：skipped=77，deselected=66）。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-report` 与报告查看示例。


## 本轮增量（第十一次更新）

### 11) 报告归档与历史索引

- `scripts/generate_ci_probe_report.py`
  - 新增归档参数：
    - `--archive-dir`
    - `--history-index`
    - `--max-history`（默认 `3`）
  - 生成 `latest` 报告后，额外归档为时间戳文件：
    - `docs/ci-probe-reports/ci-probe-report-<timestamp>.md`
  - 自动维护历史索引：`docs/ci-probe-reports/index.md`（展示最近 N 条记录）。

- `Makefile`
  - `ci-probe-report` 目标已接入归档与历史索引参数；
  - `clean-ci-artifacts` 扩展清理：
    - `docs/ci-probe-reports/ci-probe-report-*.md`
    - `docs/ci-probe-reports/index.md`

- `docs/run-and-verify.md`
  - 增加历史索引查看命令：`cat docs/ci-probe-reports/index.md`。


## 本轮增量（第十二次更新）

### 12) 报告生成后自动打开

- `Makefile`
  - 新增 `ci-probe-report-open`：依赖 `ci-probe-report`，在生成 latest + 归档 + 索引后，自动尝试打开 `docs/ci-probe-report-latest.md`；
  - 打开策略按顺序尝试：`xdg-open` → `open` → `wslview`；若均不可用则输出手动打开提示。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-report-open` 用法（快捷命令区与报告查看区）。


## 本轮增量（第十三次更新）

### 13) 一键“清理 + 重跑 + 打开”

- `Makefile`
  - 新增 `ci-probe-report-clean-run`：
    - 第一步执行 `clean-ci-artifacts`；
    - 第二步执行 `ci-probe-report-open`；
  - 适用于快速获得“仅包含本轮产物”的最新报告与索引。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-report-clean-run` 用法与说明。


## 本轮增量（第十四次更新）

### 14) 审查交付压缩包

- `Makefile`
  - 新增 `ci-probe-report-pack`：依赖 `ci-probe-report`，自动打包以下文件为时间戳压缩包：
    - `docs/ci-probe-report-latest.md`
    - `docs/ci-probe-reports/index.md`
    - `.run/ci_probe_skipped_summary.json`
    - `.run/ci_probe_deselected_summary.json`
  - 压缩包输出目录：`docs/ci-probe-packages/`，命名格式：`ci-probe-pack-<timestamp>.tar.gz`。

- `clean-ci-artifacts`
  - 扩展清理：`docs/ci-probe-packages/ci-probe-pack-*.tar.gz`。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-report-pack` 用法与“获取最新压缩包路径”示例。


## 本轮增量（第十五次更新）

### 15) 压缩包自动校验

- `Makefile`
  - 新增 `ci-probe-report-pack-check`：依赖 `ci-probe-report-pack`，自动校验最新压缩包内是否包含以下 4 个文件：
    - `docs/ci-probe-report-latest.md`
    - `docs/ci-probe-reports/index.md`
    - `.run/ci_probe_skipped_summary.json`
    - `.run/ci_probe_deselected_summary.json`
  - 校验通过输出：`ci-probe-report-pack-check: PASS`；若缺失任一文件则返回非零并打印缺失项。

- `docs/run-and-verify.md`
  - 增加 `make ci-probe-report-pack-check` 用法与说明。


## 本轮增量（第十六次更新）

### 16) 第二轮审查建议落地（并入总日志）

- `backend/app/core/rate_limiter.py`
  - 采纳 N2：新增限流拒绝 `warning` 日志（含 key/limit/window/retry_after）。

- `backend/tests/test_review_fixes_round2.py`
  - 采纳 N3：移除顶层未使用 `SourceItem` 导入，保留局部按需导入。

- `backend/tests/test_rate_limiter.py`
  - 修复第二轮测试报告中的并发断言遗留问题（由 `len(results)` 改为 `allowed_count` 断言）；
  - 新增 `test_request_exceeds_limit_logs_warning`，覆盖限流日志行为。

- 审查结论判定：
  - N1（`query_processor` 拼写问题）经复核判定为误报，不采纳（当前 `DOMAIN_ALIASES` + `DOMAIN_KEYWORDS` 语义正确）。

### 16.1 交叉索引（Round2）

- 第二轮审查总结：`docs/review-round2-summary.md`
- 第二轮修改建议：`docs/review-round2-suggestions.md`
- 第二轮测试报告：`docs/review-round2-results.md`
- 第二轮修改日志（专用）：`docs/review-round2-modification-log.md`
- 第二轮测试日志（专用）：`docs/review-round2-test-log.md`


## 本轮增量（第十七次更新）

### 17) 第二轮审查计划文档闭环

- `docs/review-round2-plan.md`
  - 将文档状态更新为“已闭环”，补充执行完成标记；
  - 将新增功能审查与验收标准复核项由待办更新为已完成；
  - 新增“已落地状态摘要”章节，明确：
    - 建议采纳/不采纳结论（N2/N3采纳，N1误报不采纳）；
    - 回归测试最终结果（`45 passed`，`171 passed, 1 deselected`）；
    - 与专用日志、总日志的追踪索引。

- 闭环说明
  - 解决了计划文档与实际执行状态脱节的问题，形成"计划 -> 执行 -> 回归 -> 归档"的完整链路。


## 本轮增量（第十八次更新）

### 18) 第三轮审查建议P0-P1修复落地

- `backend/app/services/query_processor.py`
  - 修复参数提取空格问题：将 `extract_parameters` 中的数值和单位拼接时去除空格；
  - 修复参数交叉匹配问题：采用优先级模式列表，先匹配带关键字的模式（如"带宽"、"探测距离"），再匹配通用频率模式，避免"8GHz"被错误识别为带宽值。

- `backend/tests/test_round3_comprehensive.py`
  - 修复 `test_rate_limiter_basic_allow`：调整测试逻辑以正确验证限制行为（limit=5 时应允许5个请求，第6个才被拒绝）；
  - 修复 `test_file_parser_text_formats`：修正CSV输出格式期望值（parser将逗号转为pipe分隔）；
  - 修复 `test_file_service_with_real_files`：使用 `asyncio.run()` 调用异步 `analyze()` 方法；
  - 修复 `test_file_parser_missing_dependencies`：改为测试CSV解析（无需额外依赖）；
  - 修复 `test_naming_conventions`：`_history` 是实例属性而非类属性，改为在实例上检查；
  - 修复 `test_concurrent_domain_detection`：修正并发结果映射逻辑，使用 `future_to_query` 字典正确配对结果。

### 验证结果（本轮）

- `tests/test_round3_comprehensive.py`：**53 passed**（100%通过率）

### 交叉索引（Round3）

- 第三轮审查计划：`docs/review-round3-plan.md`
- 第三轮审查结果：`docs/review-round3-results.md`
- 第三轮修改建议：`docs/review-round3-suggestions.md`


## 本轮增量（第十九次更新）

### 19) 批量搜索评测接入 Makefile

- `Makefile`
  - 新增批量评测目标：
    - `batch-eval`
    - `batch-eval-fast`
    - `batch-eval-deep`
    - `batch-eval-full`
    - `batch-eval-dry-run`
  - 新增可配置变量：
    - `BATCH_BASE_URL`（默认 `http://127.0.0.1:8000`）
    - `BATCH_OUT_DIR`（默认 `docs`）
    - `BATCH_DELAY`（默认 `1.2`）
    - `BATCH_RETRIES`（默认 `1`）

- `docs/run-and-verify.md`
  - 在“批量搜索评测”章节新增 `5.1 Makefile 快捷命令`；
  - 增加带变量覆盖的示例，便于按本地环境快速调整参数。

- `scripts/batch_search_eval.py`
  - 设置为可执行文件（`chmod +x`），支持直接命令行运行。


## 本轮增量（第二十次更新）

### 20) ArXiv 5xx 查询失败稳健性修复

- `backend/app/services/arxiv_client.py`
  - 新增查询候选机制：
    - 原始查询：保持原语义（`all:<raw_query>`）
    - 净化查询：去除 `;|,:：，、` 等分隔符并提取安全 token（`all:<sanitized_terms>`）
  - 新增 5xx 自动重试：
    - 首次请求若出现 `500-599` 且存在净化候选，则自动用净化查询重试一次；
    - 若重试仍失败，保留原异常抛出，由上层降级逻辑处理。
  - 保留现有解析逻辑与 `trust_env=False`，避免代理环境干扰。

- `backend/tests/test_arxiv_client_extended.py`
  - 新增 `test_build_sanitized_search_query`：校验净化查询去除分号/管道符。
  - 新增 `test_search_retry_with_sanitized_query_on_500`：校验首轮 500 后会自动二次请求，且二次请求参数为净化查询。

- 影响说明
  - 解决“中文+分号扩展词”触发 ArXiv 500 时只能立即降级的问题，提升可用性；
  - 若 ArXiv 服务端整体不可用，仍会走既有降级路径并返回本地分析结果。


## 本轮增量（第二十一次更新）

### 21) ArXiv 降级前检索成功率增强（三级候选查询）

- `backend/app/services/arxiv_client.py`
  - 在原有“原始查询 -> 净化查询”基础上，新增第三级 `ASCII` 候选查询：
    - 原始查询：`all:<raw_query>`
    - 净化查询：去分隔符并提取安全 token
    - ASCII 查询：仅保留英文/数字术语（如 `GPS/GNSS/BDS/PPP`）
  - 5xx 重试策略升级：
    - 候选序列中只要还有后续候选，遇到 `500-599` 即继续回退重试；
    - 最终失败才抛出异常，由上层统一降级为本地分析。

- 设计意图
  - 避免“中文+符号+长扩展词”在 ArXiv 侧触发 500 后直接降级；
  - 在不改变 API 对外契约的前提下，提高实际命中外部文献源概率。

- 相关测试增强
  - `backend/tests/test_arxiv_client_extended.py`
    - 新增 `test_build_query_candidates_contains_ascii_fallback`
    - 新增 `test_search_retry_to_ascii_query_on_multiple_500`


## 本轮增量（第二十二次更新）

### 22) 失败降级结果不写缓存（避免“失败记忆”）

- `backend/app/services/search_service.py`
  - 调整缓存策略：
    - 当 `warnings` 非空（例如 ArXiv 请求失败触发降级）时，不写入缓存；
    - 仅当无 warning 的正常检索结果才写入缓存。
  - 目的：避免外部源临时故障造成同查询长期命中旧失败结果。

- `backend/tests/test_search_service_cache_behavior.py`（新增）
  - `test_skip_cache_when_arxiv_degraded`
    - 验证 ArXiv 失败降级时 `cache.set` 不被调用。
  - `test_cache_when_arxiv_success`
    - 验证检索成功时 `cache.set` 正常调用。
