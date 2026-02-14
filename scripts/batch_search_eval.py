#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EvalCase:
    case_id: int
    domain: str
    query: str
    mode: str
    time_range: str
    check_hint: str


CASES: list[EvalCase] = [
    EvalCase(1, "radar", "2020-2025 相控阵雷达 STAP 低信噪比复杂度优化", "deep", "5y", "sources>=3；关注复杂度/鲁棒性"),
    EvalCase(2, "radar", "FMCW 雷达抗干扰目标检测方法对比与指标", "full", "5y", "sources>=4；summary应体现方法对比"),
    EvalCase(3, "radar", "多基地协同雷达数据融合在弱小目标检测中的应用", "deep", "5y", "related_topics聚焦融合/检测"),
    EvalCase(4, "radar", "雷达微多普勒特征用于目标识别的公开数据集与基线", "full", "5y", "sources含数据集线索"),
    EvalCase(5, "radar", "ISAC 中雷达波形设计对感知精度和通信速率的权衡", "deep", "3y", "follow_up_questions质量"),
    EvalCase(6, "communication", "OTFS 与 OFDM 在高移动场景误码率性能对比", "deep", "5y", "summary含高移动/BER"),
    EvalCase(7, "communication", "RIS 辅助通信相位优化算法收敛与复杂度分析", "full", "5y", "outline应含复杂度讨论"),
    EvalCase(8, "communication", "Massive MIMO 信道估计中压缩感知与深度学习对比", "deep", "5y", "key_points含估计/鲁棒性"),
    EvalCase(9, "communication", "NOMA 与 OMA 在 URLLC 短包场景时延可靠性比较", "deep", "3y", "detailed_analysis是否可用"),
    EvalCase(10, "communication", "语义通信近五年任务导向评价指标综述", "full", "5y", "related_topics包含指标体系"),
    EvalCase(11, "navigation", "GNSS 欺骗检测：信号级与位置级方法准确率对比", "deep", "5y", "summary含欺骗/检测/准确率"),
    EvalCase(12, "navigation", "GNSS/IMU/视觉融合在城市峡谷定位鲁棒性研究", "full", "5y", "sources呈现多源融合"),
    EvalCase(13, "navigation", "PPP 与 RTK 动态场景精度和收敛时间对比", "deep", "5y", "key_points含收敛时间"),
    EvalCase(14, "navigation", "北斗三号高精度定位误差建模与改正技术进展", "full", "5y", "outline覆盖误差来源"),
    EvalCase(15, "navigation", "组合导航中因子图优化与 EKF 的性能对比", "deep", "3y", "methodology字段可读"),
    EvalCase(16, "chip", "AI 加速器数据流对能效影响：WS/OS 对比", "deep", "5y", "summary含能效与数据流"),
    EvalCase(17, "chip", "Chiplet 互连（如 UCIe）对带宽延迟功耗影响", "full", "5y", "sources含互连协议线索"),
    EvalCase(18, "chip", "RISC-V 向量扩展在边缘推理中的性能功耗评估", "deep", "5y", "key_points含性能/功耗"),
    EvalCase(19, "chip", "NoC 拓扑与路由算法对多核 SoC 拥塞影响", "deep", "5y", "outline第4条体现指标"),
    EvalCase(20, "chip", "存算一体 CIM 芯片精度损失与能效收益权衡", "full", "3y", "follow_up_questions可继续实验"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="批量调用 /api/search 并生成评测报告")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="后端地址")
    parser.add_argument("--override-mode", choices=["fast", "deep", "full"], default=None, help="覆盖所有用例模式")
    parser.add_argument("--domain", choices=["radar", "communication", "navigation", "chip"], action="append", help="只跑指定领域，可重复")
    parser.add_argument("--delay", type=float, default=1.2, help="请求间隔秒数，默认 1.2")
    parser.add_argument("--timeout", type=float, default=45.0, help="单请求超时秒数")
    parser.add_argument("--max-retries", type=int, default=1, help="请求失败后重试次数")
    parser.add_argument("--out-dir", default="docs", help="输出目录")
    parser.add_argument("--dry-run", action="store_true", help="仅打印将执行的用例")
    return parser.parse_args()


def threshold_by_mode(mode: str) -> int:
    return {"fast": 2, "deep": 3, "full": 4}.get(mode, 3)


def post_json(url: str, payload: dict[str, Any], timeout: float) -> tuple[int, dict[str, str], str]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode()
            headers = {k.lower(): v for k, v in resp.headers.items()}
            text = resp.read().decode("utf-8", errors="replace")
            return status, headers, text
    except urllib.error.HTTPError as exc:
        headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        text = exc.read().decode("utf-8", errors="replace")
        return exc.code, headers, text


def evaluate_response(data: dict[str, Any], mode: str) -> dict[str, Any]:
    required_fields = ["summary", "sources", "outline", "cost_meta", "follow_up_questions", "query_meta"]
    structure_ok = all(field in data for field in required_fields)
    sources_count = len(data.get("sources", []) or [])
    min_sources = threshold_by_mode(mode)
    sources_ok = sources_count >= min_sources
    follow_up_count = len(data.get("follow_up_questions", []) or [])
    follow_up_ok = follow_up_count > 0

    score = 0
    score += 2 if structure_ok else 0
    score += 2 if sources_ok else 1 if sources_count > 0 else 0
    score += 1 if follow_up_ok else 0

    warnings = (data.get("query_meta") or {}).get("warnings") or []
    domain_detected = (data.get("query_meta") or {}).get("domain") or ""
    token_in = ((data.get("cost_meta") or {}).get("estimated_input_tokens") or 0)
    token_out = ((data.get("cost_meta") or {}).get("estimated_output_tokens") or 0)

    return {
        "structure_ok": structure_ok,
        "sources_count": sources_count,
        "min_sources": min_sources,
        "follow_up_count": follow_up_count,
        "warning_count": len(warnings),
        "warnings": " | ".join(str(item) for item in warnings),
        "domain_detected": str(domain_detected),
        "token_in": int(token_in),
        "token_out": int(token_out),
        "result_score": score,
    }


def build_report_paths(out_dir: Path) -> tuple[Path, Path, str]:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = out_dir / f"batch-search-report-{stamp}.csv"
    md_path = out_dir / f"batch-search-report-{stamp}.md"
    return csv_path, md_path, stamp


def write_csv(csv_path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "case_id",
        "domain",
        "mode",
        "time_range",
        "query",
        "status",
        "error",
        "elapsed_ms",
        "sources_count",
        "min_sources",
        "structure_ok",
        "follow_up_count",
        "warning_count",
        "domain_detected",
        "token_in",
        "token_out",
        "result_score",
        "check_hint",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as file_obj:
        writer = csv.DictWriter(file_obj, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fields})


def write_markdown(md_path: Path, rows: list[dict[str, Any]], base_url: str) -> None:
    total = len(rows)
    success_rows = [row for row in rows if row.get("status") == 200]
    success = len(success_rows)
    failed = total - success
    avg_score = round(sum(int(row.get("result_score", 0)) for row in success_rows) / max(success, 1), 2)
    avg_sources = round(sum(int(row.get("sources_count", 0)) for row in success_rows) / max(success, 1), 2)

    lines: list[str] = []
    lines.append("# 批量搜索评测报告")
    lines.append("")
    lines.append(f"- 生成时间: {dt.datetime.now().isoformat(timespec='seconds')}")
    lines.append(f"- 后端地址: `{base_url}`")
    lines.append(f"- 用例总数: {total}")
    lines.append(f"- 成功: {success}")
    lines.append(f"- 失败: {failed}")
    lines.append(f"- 成功用例平均评分: {avg_score}/5")
    lines.append(f"- 成功用例平均来源数: {avg_sources}")
    lines.append("")
    lines.append("## 明细")
    lines.append("")
    lines.append("|ID|领域|模式|状态|评分|来源数/阈值|warnings|耗时(ms)|")
    lines.append("|---:|---|---|---:|---:|---:|---:|---:|")

    for row in rows:
        lines.append(
            "|{case_id}|{domain}|{mode}|{status}|{result_score}|{sources_count}/{min_sources}|{warning_count}|{elapsed_ms}|".format(
                case_id=row.get("case_id", ""),
                domain=row.get("domain", ""),
                mode=row.get("mode", ""),
                status=row.get("status", ""),
                result_score=row.get("result_score", ""),
                sources_count=row.get("sources_count", 0),
                min_sources=row.get("min_sources", 0),
                warning_count=row.get("warning_count", 0),
                elapsed_ms=row.get("elapsed_ms", 0),
            )
        )

    failed_details = [row for row in rows if row.get("status") != 200]
    if failed_details:
        lines.append("")
        lines.append("## 失败详情")
        lines.append("")
        for row in failed_details:
            lines.append(f"- `#{row.get('case_id')}` HTTP {row.get('status')}: {row.get('error', '')}")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run() -> int:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cases = CASES
    if args.domain:
        domain_set = set(args.domain)
        cases = [case for case in cases if case.domain in domain_set]

    if args.dry_run:
        print("将执行以下用例:")
        for case in cases:
            mode = args.override_mode or case.mode
            print(f"- #{case.case_id} [{case.domain}] mode={mode} query={case.query}")
        return 0

    csv_path, md_path, _ = build_report_paths(out_dir)
    api_url = urllib.parse.urljoin(args.base_url.rstrip("/") + "/", "api/search")

    rows: list[dict[str, Any]] = []
    for idx, case in enumerate(cases):
        mode = args.override_mode or case.mode
        payload = {
            "query": case.query,
            "mode": mode,
            "domain": case.domain,
            "time_range": case.time_range,
            "source_types": [],
            "history": [],
        }

        status = 0
        headers: dict[str, str] = {}
        text = ""
        error_text = ""
        started = time.perf_counter()

        for attempt in range(args.max_retries + 1):
            status, headers, text = post_json(api_url, payload, timeout=args.timeout)
            if status == 429 and attempt < args.max_retries:
                retry_after = int(headers.get("retry-after", "1") or "1")
                time.sleep(max(1, retry_after))
                continue
            break

        elapsed_ms = int((time.perf_counter() - started) * 1000)

        base = {
            "case_id": case.case_id,
            "domain": case.domain,
            "mode": mode,
            "time_range": case.time_range,
            "query": case.query,
            "status": status,
            "error": "",
            "elapsed_ms": elapsed_ms,
            "check_hint": case.check_hint,
            "sources_count": 0,
            "min_sources": threshold_by_mode(mode),
            "structure_ok": False,
            "follow_up_count": 0,
            "warning_count": 0,
            "domain_detected": "",
            "token_in": 0,
            "token_out": 0,
            "result_score": 0,
        }

        if status != 200:
            error_text = text.strip().replace("\n", " ")[:240]
            base["error"] = error_text
            rows.append(base)
        else:
            try:
                data = json.loads(text)
                result = evaluate_response(data, mode)
                rows.append({**base, **result})
            except Exception as exc:
                base["error"] = f"JSON parse error: {exc}"
                rows.append(base)

        print(
            f"[{idx + 1:02d}/{len(cases)}] #{case.case_id} {case.domain:<13} mode={mode:<4} "
            f"HTTP={status} time={elapsed_ms}ms"
        )

        if idx < len(cases) - 1:
            time.sleep(max(0.0, args.delay))

    write_csv(csv_path, rows)
    write_markdown(md_path, rows, args.base_url)

    print("\n评测完成:")
    print(f"- CSV: {csv_path}")
    print(f"- Markdown: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
