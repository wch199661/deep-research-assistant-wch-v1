# 运行与验证

## 一键联调（推荐）

```bash
cd /home/wch-bit/文档/Deep\ Research\ learn/code
./scripts/dev_integration.sh
```

常用命令：

```bash
./scripts/dev_integration.sh start
./scripts/dev_integration.sh smoke
./scripts/dev_integration.sh test
./scripts/dev_integration.sh test all
./scripts/dev_integration.sh ci
./scripts/dev_integration.sh ci all
./scripts/dev_integration.sh open
./scripts/dev_integration.sh status
./scripts/dev_integration.sh stop
```

依赖已安装时可跳过安装：

```bash
INSTALL_DEPS=0 ./scripts/dev_integration.sh restart
```

控制“联调后自动测试”行为：

```bash
RUN_TESTS=0 ./scripts/dev_integration.sh restart
TEST_MODE=all ./scripts/dev_integration.sh restart
```

CI 机器可读摘要（JSON）：

```bash
./scripts/dev_integration.sh ci
cat .run/ci_summary.json
```

严格模式（出现 deselected 也失败）：

```bash
./scripts/dev_integration.sh ci stable --fail-on-deselected
echo $?   # 有 deselected 时返回非零（默认 20）
```

严格模式（出现 skipped 也失败）：

```bash
./scripts/dev_integration.sh ci stable --fail-on-skipped
echo $?   # 有 skipped 时返回非零（默认 21）
```

自定义严格退出码（1~255）：

```bash
./scripts/dev_integration.sh ci stable --fail-on-deselected --strict-exit-code 99
echo $?   # 命中严格策略时返回 99
```

可控 skipped 探针（仅用于验证严格策略）：

```bash
./scripts/dev_integration.sh ci stable --fail-on-skipped --strict-exit-code 77 --inject-skipped-probe
echo $?   # 预期返回 77
```

可控 deselected 探针（仅用于验证严格策略）：

```bash
./scripts/dev_integration.sh ci stable --fail-on-deselected --strict-exit-code 66 --inject-deselected-probe
echo $?   # 预期返回 66
```

也可直接执行：

```bash
make ci-probe-skipped
make ci-probe-deselected
make ci-probe-all
make ci-probe-report
make ci-probe-report-open
make ci-probe-report-clean-run
make ci-probe-report-pack
make ci-probe-report-pack-check
```

组合严格模式：

```bash
./scripts/dev_integration.sh ci stable --fail-on-deselected --fail-on-skipped --strict-exit-code 99
```

探针汇总报告（Markdown）：

```bash
make ci-probe-report
cat docs/ci-probe-report-latest.md
cat docs/ci-probe-reports/index.md
make ci-probe-report-open
make ci-probe-report-clean-run
make ci-probe-report-pack
make ci-probe-report-pack-check
ls -1t docs/ci-probe-packages/ci-probe-pack-*.tar.gz | head -n 1
```

## 1) 启动后端

```bash
cd backend
./run.sh
```

## 2) 启动前端

```bash
cd ../frontend
python -m http.server 5173
```

打开：`http://127.0.0.1:5173`

## 3) 执行测试

推荐一键命令（项目根目录）：

```bash
cd /home/wch-bit/文档/Deep\ Research\ learn/code
make test
make ci-probe-skipped      # 校验 fail-on-skipped + strict-exit-code 组合
make ci-probe-deselected   # 校验 fail-on-deselected + strict-exit-code 组合
make ci-probe-all          # 顺序执行 skipped + deselected 双探针
make ci-probe-report       # 运行双探针并生成 Markdown 汇总
make ci-probe-report-open  # 生成报告后自动尝试打开 latest 文件
make ci-probe-report-clean-run  # 先清理历史，再生成并打开最新报告
make ci-probe-report-pack  # 生成报告并打包 latest/index/两份 probe JSON
make ci-probe-report-pack-check  # 生成并校验压缩包文件完整性（PASS/FAIL）
make clean-ci-artifacts    # 清理 backend/.run 旧版摘要 + .run 探针/汇总产物 + docs 归档索引/压缩包
```

或直接调用脚本：

```bash
./scripts/test_all.sh stable
./scripts/test_all.sh all
./scripts/test_all.sh stable --fail-on-deselected --strict-exit-code 99
./scripts/test_all.sh stable --fail-on-skipped --strict-exit-code 77 --inject-skipped-probe
./scripts/test_all.sh stable --fail-on-deselected --strict-exit-code 66 --inject-deselected-probe
WITH_COV=1 ./scripts/test_all.sh stable
```

传统方式：

```bash
cd ../backend
source .venv/bin/activate
pytest -q
```

## 4) 快速联调用例

1. 选择“雷达搜索”。
2. 输入：`2020-2024 相控阵雷达 STAP 复杂度优化`。
3. 模式选“深入”或“全面”。
4. 检查：大纲、来源列表、成本估算、warnings。
5. 上传 `txt/pdf/csv/docx/xlsx` 文件查看摘要与指标提取。

## 5) 批量搜索评测（20条实验清单）

在项目根目录运行：

```bash
cd /home/wch-bit/文档/Deep\ Research\ learn/code
python scripts/batch_search_eval.py --base-url http://127.0.0.1:8000
```

常用参数：

```bash
# 仅预览将执行的用例
python scripts/batch_search_eval.py --dry-run

# 全部用例强制 fast（最低成本筛选）
python scripts/batch_search_eval.py --override-mode fast

# 仅跑雷达与通信
python scripts/batch_search_eval.py --domain radar --domain communication

# 指定输出目录与重试次数
python scripts/batch_search_eval.py --out-dir docs --max-retries 2
```

输出文件：

- `docs/batch-search-report-<timestamp>.csv`
- `docs/batch-search-report-<timestamp>.md`

建议执行策略：

1. 先 `--override-mode fast` 跑全量 20 条，筛选高价值问题；
2. 再对高价值问题按默认推荐模式重跑；
3. 重点关注 `sources_count`、`result_score`、`warning_count` 字段。

### 5.1 Makefile 快捷命令

```bash
# 按用例推荐模式执行（deep/full混合）
make batch-eval

# 最低成本首轮筛选（全部 fast）
make batch-eval-fast

# 全部 deep / full
make batch-eval-deep
make batch-eval-full

# 仅预览批量用例，不实际请求后端
make batch-eval-dry-run
```

自定义参数示例：

```bash
make batch-eval-fast BATCH_BASE_URL=http://127.0.0.1:8000 BATCH_DELAY=0.8 BATCH_RETRIES=2 BATCH_OUT_DIR=docs
```
