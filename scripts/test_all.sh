#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
REPORT_DIR="$ROOT_DIR/docs"
RUN_DIR="$ROOT_DIR/.run"

MODE="stable" # stable | all
WITH_COV="${WITH_COV:-0}"
PYTHON_BIN="${PYTHON_BIN:-$BACKEND_DIR/.venv/bin/python}"
JSON_OUT="${JSON_OUT:-}"
FAIL_ON_DESELECTED="${FAIL_ON_DESELECTED:-0}"
FAIL_ON_SKIPPED="${FAIL_ON_SKIPPED:-0}"
STRICT_EXIT_CODE="${STRICT_EXIT_CODE:-}"
STRICT_EXIT_CODE_EFFECTIVE=""
INJECT_SKIPPED_PROBE="${INJECT_SKIPPED_PROBE:-0}"
INJECT_DESELECTED_PROBE="${INJECT_DESELECTED_PROBE:-0}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    stable|all)
      MODE="$1"
      shift
      ;;
    --json)
      JSON_OUT="$2"
      shift 2
      ;;
    --fail-on-deselected)
      FAIL_ON_DESELECTED="1"
      shift
      ;;
    --fail-on-skipped)
      FAIL_ON_SKIPPED="1"
      shift
      ;;
    --strict-exit-code)
      STRICT_EXIT_CODE="$2"
      shift 2
      ;;
    --inject-skipped-probe)
      INJECT_SKIPPED_PROBE="1"
      shift
      ;;
    --inject-deselected-probe)
      INJECT_DESELECTED_PROBE="1"
      shift
      ;;
    *)
      echo "[test-all] 未知参数: $1" >&2
      echo "[test-all] 用法: ./scripts/test_all.sh [stable|all] [--json <path>] [--fail-on-deselected] [--fail-on-skipped] [--strict-exit-code <N>] [--inject-skipped-probe] [--inject-deselected-probe]" >&2
      exit 1
      ;;
  esac
done

if [[ -n "$STRICT_EXIT_CODE" ]]; then
  if ! [[ "$STRICT_EXIT_CODE" =~ ^[0-9]+$ ]] || [[ "$STRICT_EXIT_CODE" -le 0 ]] || [[ "$STRICT_EXIT_CODE" -gt 255 ]]; then
    echo "[test-all] --strict-exit-code 必须是 1~255 的整数" >&2
    exit 2
  fi
fi

if [[ "$INJECT_SKIPPED_PROBE" != "0" && "$INJECT_SKIPPED_PROBE" != "1" ]]; then
  echo "[test-all] INJECT_SKIPPED_PROBE 仅支持 0 或 1" >&2
  exit 2
fi

if [[ "$INJECT_DESELECTED_PROBE" != "0" && "$INJECT_DESELECTED_PROBE" != "1" ]]; then
  echo "[test-all] INJECT_DESELECTED_PROBE 仅支持 0 或 1" >&2
  exit 2
fi

if [[ -n "$JSON_OUT" && "$JSON_OUT" != /* ]]; then
  JSON_OUT="$ROOT_DIR/$JSON_OUT"
fi

mkdir -p "$RUN_DIR" "$REPORT_DIR"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "[test-all] 未找到可执行 Python: $PYTHON_BIN" >&2
  echo "[test-all] 请先创建并安装后端虚拟环境（backend/.venv）" >&2
  exit 1
fi

cd "$BACKEND_DIR"

TIMESTAMP="$(date +"%Y%m%d_%H%M%S")"
REPORT_FILE="$REPORT_DIR/test_report_${TIMESTAMP}.txt"
LAST_PYTEST_OUTPUT=""
MAIN_EXIT_CODE=0
STRICT_TRIGGERED=0
STRICT_REASON=""
SKIP_PROBE_FILE=""
DESELECTED_PROBE_FILE=""

log() {
  echo "[test-all] $*"
}

strict_code_or_default() {
  local default_code="$1"
  if [[ -n "$STRICT_EXIT_CODE" ]]; then
    echo "$STRICT_EXIT_CODE"
  else
    echo "$default_code"
  fi
}

run_pytest() {
  local desc="$1"
  shift

  local output_file
  output_file="$(mktemp "$RUN_DIR/pytest_${desc// /_}_XXXX.log")"

  log "RUN: $desc"
  set +e
  "$PYTHON_BIN" -m pytest "$@" 2>&1 | tee "$output_file" | tee -a "$REPORT_FILE"
  local code=${PIPESTATUS[0]}
  set -e

  LAST_PYTEST_OUTPUT="$output_file"
  return "$code"
}

write_json_summary() {
  local json_path="$1"
  local status="$2"
  local exit_code="$3"

  mkdir -p "$(dirname "$json_path")"

  "$PYTHON_BIN" - <<'PY' "$LAST_PYTEST_OUTPUT" "$json_path" "$MODE" "$status" "$exit_code" "$REPORT_FILE" "$PYTHON_BIN" "$WITH_COV" "$FAIL_ON_DESELECTED" "$FAIL_ON_SKIPPED" "$STRICT_TRIGGERED" "$STRICT_REASON" "$STRICT_EXIT_CODE" "$STRICT_EXIT_CODE_EFFECTIVE" "$INJECT_SKIPPED_PROBE" "$INJECT_DESELECTED_PROBE"
import json
import re
import sys
from pathlib import Path

input_log = Path(sys.argv[1])
output_json = Path(sys.argv[2])
mode = sys.argv[3]
status = sys.argv[4]
exit_code = int(sys.argv[5])
report_file = sys.argv[6]
python_bin = sys.argv[7]
with_cov = sys.argv[8]
fail_on_deselected = sys.argv[9] == "1"
fail_on_skipped = sys.argv[10] == "1"
strict_triggered = sys.argv[11] == "1"
strict_reason = sys.argv[12]
strict_exit_code_config = int(sys.argv[13]) if sys.argv[13] else None
strict_exit_code_effective = int(sys.argv[14]) if sys.argv[14] else None
inject_skipped_probe = sys.argv[15] == "1"
inject_deselected_probe = sys.argv[16] == "1"

text = input_log.read_text(encoding="utf-8", errors="ignore") if input_log.exists() else ""

summary_line = ""
for line in text.splitlines():
    if " in " in line and any(token in line for token in ["passed", "failed", "error", "deselected", "skipped", "xfailed", "xpassed"]):
        summary_line = line.strip()

counts = {
    "passed": 0,
    "failed": 0,
    "errors": 0,
    "skipped": 0,
    "deselected": 0,
    "xfailed": 0,
    "xpassed": 0,
}

for num, label in re.findall(r"(\d+)\s+(passed|failed|error|errors|skipped|deselected|xfailed|xpassed)", text):
    n = int(num)
    if label in ("error", "errors"):
        counts["errors"] += n
    else:
        counts[label] += n

payload = {
    "status": status,
    "exit_code": exit_code,
    "mode": mode,
    "with_cov": with_cov == "1",
    "fail_on_deselected": fail_on_deselected,
    "fail_on_skipped": fail_on_skipped,
    "strict_triggered": strict_triggered,
    "strict_reason": strict_reason,
    "strict_exit_code_config": strict_exit_code_config,
    "strict_exit_code_effective": strict_exit_code_effective,
    "inject_skipped_probe": inject_skipped_probe,
    "inject_deselected_probe": inject_deselected_probe,
    "python": python_bin,
    "summary_line": summary_line,
    "counts": counts,
    "report_file": report_file,
    "source_log": str(input_log),
}

output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False))
PY
}

{
  echo "Deep Research Test Report"
  echo "time: $(date)"
  echo "mode: $MODE"
  echo "python: $PYTHON_BIN"
  echo "========================================"
} > "$REPORT_FILE"

if [[ "$INJECT_SKIPPED_PROBE" == "1" ]]; then
  SKIP_PROBE_FILE="$RUN_DIR/strict_skip_probe_${TIMESTAMP}.py"
  cat > "$SKIP_PROBE_FILE" <<'PY'
import pytest


@pytest.mark.skip(reason="strict skipped policy probe")
def test_strict_skipped_policy_probe():
    assert True
PY
  log "已注入 skipped probe: $SKIP_PROBE_FILE"
fi

if [[ "$INJECT_DESELECTED_PROBE" == "1" ]]; then
  DESELECTED_PROBE_FILE="$RUN_DIR/strict_deselected_probe_${TIMESTAMP}.py"
  cat > "$DESELECTED_PROBE_FILE" <<'PY'
import pytest


@pytest.mark.network
def test_strict_deselected_policy_probe():
    assert True
PY
  log "已注入 deselected probe: $DESELECTED_PROBE_FILE"
fi

PROBE_TARGETS=()
if [[ -n "$SKIP_PROBE_FILE" ]]; then
  PROBE_TARGETS+=("$SKIP_PROBE_FILE")
fi
if [[ -n "$DESELECTED_PROBE_FILE" ]]; then
  PROBE_TARGETS+=("$DESELECTED_PROBE_FILE")
fi

if [[ "$MODE" == "stable" ]]; then
  # 稳定回归集合：不依赖真实网络/HTTP传输层
  STABLE_TARGETS=(
    tests/test_api_smoke.py
    tests/test_integration_extended.py
    tests/test_query_processor.py
    tests/test_query_processor_extended.py
    tests/test_summarizer.py
    tests/test_summarizer_extended.py
    tests/test_review_fixes.py
    tests/test_cache_service_extended.py
    tests/test_file_parser_extended.py
    tests/test_arxiv_client_extended.py
  )
  if [[ "${#PROBE_TARGETS[@]}" -gt 0 ]]; then
    run_pytest "stable suite" -q "${PROBE_TARGETS[@]}" "${STABLE_TARGETS[@]}" -m 'not slow and not network' || MAIN_EXIT_CODE=$?
  else
    run_pytest "stable suite" -q "${STABLE_TARGETS[@]}" -m 'not slow and not network' || MAIN_EXIT_CODE=$?
  fi
elif [[ "$MODE" == "all" ]]; then
  # 全量集合（仍默认跳过明确网络慢测）
  if [[ "${#PROBE_TARGETS[@]}" -gt 0 ]]; then
    run_pytest "full suite" -q "${PROBE_TARGETS[@]}" tests -m 'not slow and not network' || MAIN_EXIT_CODE=$?
  else
    run_pytest "full suite" -q tests -m 'not slow and not network' || MAIN_EXIT_CODE=$?
  fi
else
  echo "[test-all] 未知模式: $MODE（可选: stable | all）" >&2
  exit 1
fi

DESELECTED_COUNT=0
SKIPPED_COUNT=0
if [[ -n "$LAST_PYTEST_OUTPUT" && -f "$LAST_PYTEST_OUTPUT" ]]; then
  DESELECTED_COUNT="$( (grep -Eo '[0-9]+ deselected' "$LAST_PYTEST_OUTPUT" || true) | awk '{sum+=$1} END{print sum+0}')"
  SKIPPED_COUNT="$( (grep -Eo '[0-9]+ skipped' "$LAST_PYTEST_OUTPUT" || true) | awk '{sum+=$1} END{print sum+0}')"
fi

if [[ "$FAIL_ON_DESELECTED" == "1" && "$DESELECTED_COUNT" -gt 0 ]]; then
  STRICT_TRIGGERED=1
  STRICT_REASON="deselected"
  log "检测到 deselected=$DESELECTED_COUNT，严格模式判定失败"
  if [[ "$MAIN_EXIT_CODE" -eq 0 ]]; then
    STRICT_EXIT_CODE_EFFECTIVE="$(strict_code_or_default 20)"
    MAIN_EXIT_CODE="$STRICT_EXIT_CODE_EFFECTIVE"
  fi
fi

if [[ "$FAIL_ON_SKIPPED" == "1" && "$SKIPPED_COUNT" -gt 0 ]]; then
  STRICT_TRIGGERED=1
  if [[ -n "$STRICT_REASON" ]]; then
    STRICT_REASON="$STRICT_REASON,skipped"
  else
    STRICT_REASON="skipped"
  fi
  log "检测到 skipped=$SKIPPED_COUNT，严格模式判定失败"
  if [[ "$MAIN_EXIT_CODE" -eq 0 ]]; then
    STRICT_EXIT_CODE_EFFECTIVE="$(strict_code_or_default 21)"
    MAIN_EXIT_CODE="$STRICT_EXIT_CODE_EFFECTIVE"
  fi
fi

if [[ "$WITH_COV" == "1" ]]; then
  log "RUN: coverage"
  "$PYTHON_BIN" -m pytest tests \
    --cov=app \
    --cov-report=term-missing \
    --cov-report=html:htmlcov \
    -m 'not slow and not network' | tee -a "$REPORT_FILE"
fi

if [[ -n "$JSON_OUT" ]]; then
  status="passed"
  if [[ "$MAIN_EXIT_CODE" -ne 0 ]]; then
    status="failed"
  fi
  write_json_summary "$JSON_OUT" "$status" "$MAIN_EXIT_CODE"
fi

if [[ -n "$SKIP_PROBE_FILE" && -f "$SKIP_PROBE_FILE" ]]; then
  rm -f "$SKIP_PROBE_FILE"
fi
if [[ -n "$DESELECTED_PROBE_FILE" && -f "$DESELECTED_PROBE_FILE" ]]; then
  rm -f "$DESELECTED_PROBE_FILE"
fi

log "测试完成，报告: $REPORT_FILE"
exit "$MAIN_EXIT_CODE"
