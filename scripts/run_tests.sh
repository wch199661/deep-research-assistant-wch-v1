#!/bin/bash
# 测试运行脚本
# 用于快速执行代码测试并生成报告

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 项目根目录
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
REPORT_DIR="$PROJECT_ROOT/docs"

echo -e "${GREEN}======================================${NC}"
echo -e "${GREEN}  Deep Research 测试执行脚本${NC}"
echo -e "${GREEN}======================================${NC}"
echo ""

# 检查依赖
echo -e "${YELLOW}[1/5] 检查Python环境...${NC}"
cd "$BACKEND_DIR"

if [ ! -d ".venv" ]; then
    echo -e "${RED}错误: 虚拟环境不存在，请先创建${NC}"
    exit 1
fi

source .venv/bin/activate

# 安装依赖
echo -e "${YELLOW}[2/5] 安装/更新依赖...${NC}"
pip install -q pytest pytest-asyncio pytest-cov 2>/dev/null || true
pip install -r requirements.txt -q 2>/dev/null || true
echo -e "${GREEN}依赖检查完成${NC}"
echo ""

# 创建测试报告目录
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
REPORT_FILE="$REPORT_DIR/test_report_$TIMESTAMP.txt"

echo -e "${YELLOW}[3/5] 运行测试套件...${NC}"
echo "测试开始时间: $(date)" > "$REPORT_FILE"
echo "================================" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

# 运行原始测试
echo -e "${GREEN}运行原始测试...${NC}"
python -m pytest tests/test_query_processor.py tests/test_summarizer.py tests/test_api_smoke.py \
    -v --tb=short 2>&1 | tee -a "$REPORT_FILE"
ORIGINAL_RESULT=$?

echo "" >> "$REPORT_FILE"
echo "================================" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

# 运行扩展测试
echo -e "${GREEN}运行扩展测试...${NC}"
python -m pytest tests/test_query_processor_extended.py \
    tests/test_summarizer_extended.py \
    tests/test_file_parser_extended.py \
    tests/test_cache_service_extended.py \
    tests/test_integration_extended.py \
    -v --tb=short 2>&1 | tee -a "$REPORT_FILE"
EXTENDED_RESULT=$?

# 统计结果
echo "" >> "$REPORT_FILE"
echo "================================" >> "$REPORT_FILE"
echo "测试结束时间: $(date)" >> "$REPORT_FILE"

# 生成摘要
if [ $ORIGINAL_RESULT -eq 0 ] && [ $EXTENDED_RESULT -eq 0 ]; then
    STATUS="${GREEN}通过${NC}"
else
    STATUS="${RED}有失败${NC}"
fi

echo ""
echo -e "${YELLOW}[4/5] 测试摘要${NC}"
echo -e "测试状态: $STATUS"
echo -e "详细报告: $REPORT_FILE"

# 显示快速统计
if command -v grep >/dev/null 2>&1; then
    TOTAL=$(grep -c "^tests/" "$REPORT_FILE" || echo "0")
    PASSED=$(grep " PASSED" "$REPORT_FILE" | wc -l || echo "0")
    FAILED=$(grep " FAILED" "$REPORT_FILE" | wc -l || echo "0")

    echo -e "  总测试数: $TOTAL"
    echo -e "  通过: ${GREEN}$PASSED${NC}"
    echo -e "  失败: ${RED}$FAILED${NC}"

    if [ $FAILED -gt 0 ]; then
        echo ""
        echo -e "${RED}失败的测试:${NC}"
        grep " FAILED" "$REPORT_FILE" | sed 's/^/  /' | head -10
    fi
fi

# 代码覆盖率测试（可选）
echo ""
read -p "$(echo -e ${YELLOW}[5/5] 是否运行代码覆盖率测试? (y/N): ${NC})" -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${GREEN}运行覆盖率测试...${NC}"
    python -m pytest tests/ \
        --cov=app \
        --cov-report=html \
        --cov-report=term-missing \
        --tb=short \
        2>&1 | tee -a "$REPORT_FILE"

    echo -e "${GREEN}覆盖率报告已生成: $BACKEND_DIR/htmlcov/index.html${NC}"
fi

# 完成
echo ""
echo -e "${GREEN}======================================${NC}"
echo -e "${GREEN}  测试执行完成${NC}"
echo -e "${GREEN}======================================${NC}"
echo ""
echo -e "查看完整报告: ${YELLOW}cat $REPORT_FILE${NC}"
echo -e "修改建议文档: ${YELLOW}$REPORT_DIR/modification-suggestions.md${NC}"
