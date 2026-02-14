#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
RUN_DIR="$ROOT_DIR/.run"

BACKEND_URL="${BACKEND_URL:-http://127.0.0.1:8000}"
FRONTEND_URL="${FRONTEND_URL:-http://127.0.0.1:5173}"
INSTALL_DEPS="${INSTALL_DEPS:-1}"
RUN_TESTS="${RUN_TESTS:-1}"
TEST_MODE="${TEST_MODE:-stable}"

BACKEND_LOG="$RUN_DIR/backend.log"
FRONTEND_LOG="$RUN_DIR/frontend.log"
BACKEND_PID_FILE="$RUN_DIR/backend.pid"
FRONTEND_PID_FILE="$RUN_DIR/frontend.pid"

mkdir -p "$RUN_DIR"

log() {
  echo "[dev-integration] $*"
}

require_cmd() {
  local command_name="$1"
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "缺少命令: $command_name" >&2
    exit 1
  fi
}

is_running_pid() {
  local pid="$1"
  kill -0 "$pid" >/dev/null 2>&1
}

stop_by_pid_file() {
  local pid_file="$1"
  local name="$2"

  if [[ ! -f "$pid_file" ]]; then
    return 0
  fi

  local pid
  pid="$(cat "$pid_file")"
  if [[ -n "$pid" ]] && is_running_pid "$pid"; then
    log "停止 $name (pid=$pid)"
    kill "$pid" >/dev/null 2>&1 || true
    sleep 1
    if is_running_pid "$pid"; then
      kill -9 "$pid" >/dev/null 2>&1 || true
    fi
  fi

  rm -f "$pid_file"
}

wait_http_ready() {
  local url="$1"
  local max_try="${2:-40}"
  local attempt=1

  while (( attempt <= max_try )); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
    ((attempt++))
  done

  return 1
}

start_backend() {
  require_cmd python
  require_cmd curl

  stop_by_pid_file "$BACKEND_PID_FILE" "backend"

  cd "$BACKEND_DIR"
  if [[ ! -d ".venv" ]]; then
    log "创建后端虚拟环境"
    python -m venv .venv
  fi

  # shellcheck disable=SC1091
  source .venv/bin/activate

  if [[ "$INSTALL_DEPS" == "1" ]]; then
    log "安装/更新后端依赖（INSTALL_DEPS=1）"
    pip install -r requirements.txt >>"$BACKEND_LOG" 2>&1
  else
    log "跳过依赖安装（INSTALL_DEPS=$INSTALL_DEPS）"
  fi

  log "启动后端: $BACKEND_URL"
  nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 >>"$BACKEND_LOG" 2>&1 &
  echo $! >"$BACKEND_PID_FILE"

  if ! wait_http_ready "$BACKEND_URL/health" 45; then
    echo "后端启动失败，请查看日志: $BACKEND_LOG" >&2
    exit 1
  fi
  log "后端就绪"
}

start_frontend() {
  require_cmd python
  require_cmd curl

  stop_by_pid_file "$FRONTEND_PID_FILE" "frontend"

  cd "$FRONTEND_DIR"
  log "启动前端: $FRONTEND_URL"
  nohup python -m http.server 5173 >>"$FRONTEND_LOG" 2>&1 &
  echo $! >"$FRONTEND_PID_FILE"

  if ! wait_http_ready "$FRONTEND_URL" 30; then
    echo "前端启动失败，请查看日志: $FRONTEND_LOG" >&2
    exit 1
  fi
  log "前端就绪"
}

run_smoke() {
  require_cmd curl
  require_cmd python

  log "执行接口烟测"

  curl -fsS "$BACKEND_URL/health" >"$RUN_DIR/health.json"
  curl -fsS "$BACKEND_URL/api/suggestions?q=%E9%9B%B7%E8%BE%BE" >"$RUN_DIR/suggestions.json"

  cat >"$RUN_DIR/search_payload.json" <<'EOF'
{
  "query": "2020-2024 相控阵雷达 STAP 复杂度优化",
  "mode": "fast",
  "domain": "radar",
  "time_range": "5y",
  "source_types": [],
  "history": []
}
EOF

  curl -fsS -X POST "$BACKEND_URL/api/search" \
    -H "Content-Type: application/json" \
    -d @"$RUN_DIR/search_payload.json" >"$RUN_DIR/search.json"

  cat >"$RUN_DIR/upload_sample.txt" <<'EOF'
SNR > 12 dB
carrier 3.5 GHz
Massive MIMO simulation notes
EOF

  curl -fsS -X POST "$BACKEND_URL/api/files/analyze" \
    -F "file=@$RUN_DIR/upload_sample.txt" >"$RUN_DIR/file_analyze.json"

  curl -fsS "$FRONTEND_URL" >"$RUN_DIR/frontend_index.html"

  python - "$RUN_DIR" <<'PY'
import json
import sys
from pathlib import Path

run_dir = Path(sys.argv[1])
health = json.loads((run_dir / "health.json").read_text())
suggestions = json.loads((run_dir / "suggestions.json").read_text())
search = json.loads((run_dir / "search.json").read_text())
file_result = json.loads((run_dir / "file_analyze.json").read_text())

print("== 联调结果 ==")
print("health:", health.get("status"))
print("suggestions:", len(suggestions.get("suggestions", [])))
print("search fields:", all(k in search for k in ["summary", "sources", "outline", "cost_meta"]))
print("search sources:", len(search.get("sources", [])))
print("file summary:", bool(file_result.get("summary")))
print("file metrics:", len(file_result.get("extracted_metrics", [])))
PY

  log "烟测完成。结果文件位于: $RUN_DIR"
}

run_tests() {
  local mode="${1:-$TEST_MODE}"

  require_cmd bash
  cd "$ROOT_DIR"

  log "执行回归测试: mode=$mode"
  if command -v make >/dev/null 2>&1; then
    if [[ "$mode" == "all" ]]; then
      make test-all
    else
      make test
    fi
  else
    ./scripts/test_all.sh "$mode"
  fi

  log "回归测试通过"
}

run_tests_if_enabled() {
  if [[ "$RUN_TESTS" == "1" ]]; then
    run_tests "$TEST_MODE"
  else
    log "已跳过回归测试（RUN_TESTS=$RUN_TESTS）"
  fi
}

run_ci_bundle() {
  local ci_mode="${1:-$TEST_MODE}"
  shift || true
  local strict_args=("$@")
  local ci_json="$RUN_DIR/ci_summary.json"

  log "执行 CI bundle: mode=$ci_mode"
  ./scripts/test_all.sh "$ci_mode" --json "$ci_json" "${strict_args[@]}"

  if [[ -f "$ci_json" ]]; then
    log "CI JSON 摘要: $ci_json"
    cat "$ci_json"
  else
    log "未生成 CI JSON 摘要"
    return 1
  fi
}

show_status() {
  local backend_state="stopped"
  local frontend_state="stopped"

  if [[ -f "$BACKEND_PID_FILE" ]] && is_running_pid "$(cat "$BACKEND_PID_FILE")"; then
    backend_state="running(pid=$(cat "$BACKEND_PID_FILE"))"
  fi
  if [[ -f "$FRONTEND_PID_FILE" ]] && is_running_pid "$(cat "$FRONTEND_PID_FILE")"; then
    frontend_state="running(pid=$(cat "$FRONTEND_PID_FILE"))"
  fi

  echo "backend: $backend_state"
  echo "frontend: $frontend_state"
  echo "backend_log: $BACKEND_LOG"
  echo "frontend_log: $FRONTEND_LOG"
}

stop_all() {
  stop_by_pid_file "$BACKEND_PID_FILE" "backend"
  stop_by_pid_file "$FRONTEND_PID_FILE" "frontend"
  log "全部服务已停止"
}

usage() {
  cat <<'EOF'
用法:
  ./scripts/dev_integration.sh           # 启动前后端、执行烟测，并自动跑回归测试
  ./scripts/dev_integration.sh start     # 只启动前后端
  ./scripts/dev_integration.sh smoke     # 只执行烟测（需服务已启动）
  ./scripts/dev_integration.sh test      # 仅执行回归测试（默认 stable）
  ./scripts/dev_integration.sh test all  # 执行全量回归（跳过 slow/network）
  ./scripts/dev_integration.sh ci        # 生成机器可读 CI JSON 摘要
  ./scripts/dev_integration.sh ci all    # 全量模式 CI JSON 摘要
  ./scripts/dev_integration.sh ci stable --fail-on-deselected  # 严格模式
  ./scripts/dev_integration.sh ci stable --fail-on-skipped     # 跳过也失败
  ./scripts/dev_integration.sh ci stable --fail-on-deselected --fail-on-skipped
  ./scripts/dev_integration.sh ci stable --fail-on-deselected --strict-exit-code 99
  ./scripts/dev_integration.sh ci stable --fail-on-skipped --strict-exit-code 99
  ./scripts/dev_integration.sh ci stable --fail-on-skipped --strict-exit-code 77 --inject-skipped-probe
  ./scripts/dev_integration.sh ci stable --fail-on-deselected --strict-exit-code 66 --inject-deselected-probe
  ./scripts/dev_integration.sh open      # 打开前端页面
  ./scripts/dev_integration.sh stop      # 停止前后端
  ./scripts/dev_integration.sh restart   # 重启、烟测，并自动跑回归测试
  ./scripts/dev_integration.sh status    # 查看状态与日志路径

环境变量:
  INSTALL_DEPS=0   跳过 pip 安装（依赖已装好时可加速）
  RUN_TESTS=0      执行 all/restart 时跳过回归测试
  TEST_MODE=all    执行 all/restart 时使用全量回归模式
  BACKEND_URL      默认 http://127.0.0.1:8000
  FRONTEND_URL     默认 http://127.0.0.1:5173
EOF
}

open_frontend() {
  local url="$FRONTEND_URL"

  if command -v xdg-open >/dev/null 2>&1; then
    nohup xdg-open "$url" >/dev/null 2>&1 &
    log "已尝试打开浏览器: $url"
    return 0
  fi

  if command -v open >/dev/null 2>&1; then
    nohup open "$url" >/dev/null 2>&1 &
    log "已尝试打开浏览器: $url"
    return 0
  fi

  if command -v wslview >/dev/null 2>&1; then
    nohup wslview "$url" >/dev/null 2>&1 &
    log "已尝试打开浏览器: $url"
    return 0
  fi

  log "未找到可用的系统打开命令，请手动访问: $url"
}

main() {
  local command="${1:-all}"

  case "$command" in
    all)
      start_backend
      start_frontend
      run_smoke
      run_tests_if_enabled
      ;;
    start)
      start_backend
      start_frontend
      ;;
    smoke)
      run_smoke
      ;;
    test)
      run_tests "${2:-$TEST_MODE}"
      ;;
    ci)
      run_ci_bundle "${2:-$TEST_MODE}" "${@:3}"
      ;;
    open)
      open_frontend
      ;;
    stop)
      stop_all
      ;;
    restart)
      stop_all
      start_backend
      start_frontend
      run_smoke
      run_tests_if_enabled
      ;;
    status)
      show_status
      ;;
    -h|--help|help)
      usage
      ;;
    *)
      echo "未知命令: $command" >&2
      usage
      exit 1
      ;;
  esac
}

main "$@"
