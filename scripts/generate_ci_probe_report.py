#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path


def load_summary(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"summary not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def get_count(payload: dict, key: str) -> int:
    counts = payload.get("counts") or {}
    value = counts.get(key, 0)
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def fmt_probe_block(title: str, payload: dict) -> str:
    return "\n".join(
        [
            f"## {title}",
            "",
            f"- status: `{payload.get('status')}`",
            f"- exit_code: `{payload.get('exit_code')}`",
            f"- strict_reason: `{payload.get('strict_reason')}`",
            f"- strict_exit_code_effective: `{payload.get('strict_exit_code_effective')}`",
            f"- inject_skipped_probe: `{payload.get('inject_skipped_probe')}`",
            f"- inject_deselected_probe: `{payload.get('inject_deselected_probe')}`",
            f"- summary_line: `{payload.get('summary_line', '')}`",
            f"- passed: `{get_count(payload, 'passed')}`",
            f"- skipped: `{get_count(payload, 'skipped')}`",
            f"- deselected: `{get_count(payload, 'deselected')}`",
            f"- report_file: `{payload.get('report_file')}`",
            f"- source_log: `{payload.get('source_log')}`",
        ]
    )


def unique_archive_path(archive_dir: Path, stamp: str) -> Path:
    base = archive_dir / f"ci-probe-report-{stamp}.md"
    if not base.exists():
        return base

    suffix = 2
    while True:
        candidate = archive_dir / f"ci-probe-report-{stamp}-{suffix}.md"
        if not candidate.exists():
            return candidate
        suffix += 1


def parse_report_meta(report_path: Path) -> tuple[str, str]:
    text = report_path.read_text(encoding="utf-8", errors="ignore")
    generated_at = ""
    verdict = "UNKNOWN"

    generated_match = re.search(r"^generated_at:\s*`([^`]+)`", text, re.MULTILINE)
    verdict_match = re.search(r"^verdict:\s*`([^`]+)`", text, re.MULTILINE)

    if generated_match:
        generated_at = generated_match.group(1)
    if verdict_match:
        verdict = verdict_match.group(1)

    return generated_at, verdict


def to_rel_link(target: Path, base_dir: Path) -> str:
    rel = os.path.relpath(target, start=base_dir)
    return rel.replace("\\", "/")


def write_history_index(
    archive_dir: Path,
    index_path: Path,
    latest_report_path: Path,
    generated_at: str,
    max_history: int,
) -> None:
    archive_files = sorted(
        archive_dir.glob("ci-probe-report-*.md"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    recent = archive_files[:max_history]

    lines = [
        "# CI Probe Report History",
        "",
        f"updated_at: `{generated_at}`",
        f"latest_report: `[{latest_report_path.name}]({to_rel_link(latest_report_path, index_path.parent)})`",
        f"archive_dir: `{archive_dir}`",
        f"total_archives: `{len(archive_files)}`",
        f"recent_limit: `{max_history}`",
        "",
        "## Recent Reports",
        "",
    ]

    if not recent:
        lines.append("- (none)")
    else:
        for report in recent:
            report_generated_at, report_verdict = parse_report_meta(report)
            lines.append(
                f"- `[{report.name}]({to_rel_link(report, index_path.parent)})` | "
                f"generated_at=`{report_generated_at}` | verdict=`{report_verdict}`"
            )

    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate CI probe markdown report")
    parser.add_argument("--skipped", required=True, help="Path to skipped probe summary JSON")
    parser.add_argument("--deselected", required=True, help="Path to deselected probe summary JSON")
    parser.add_argument("--output", required=True, help="Markdown output path")
    parser.add_argument("--archive-dir", help="Directory to archive timestamped markdown reports")
    parser.add_argument("--history-index", help="Path to markdown index file for archived reports")
    parser.add_argument("--max-history", type=int, default=3, help="Max recent archive entries shown in index")
    args = parser.parse_args()

    if args.max_history <= 0:
        parser.error("--max-history must be > 0")
    if args.history_index and not args.archive_dir:
        parser.error("--history-index requires --archive-dir")

    skipped_path = Path(args.skipped)
    deselected_path = Path(args.deselected)
    output_path = Path(args.output)
    archive_dir = Path(args.archive_dir) if args.archive_dir else None
    history_index = Path(args.history_index) if args.history_index else None

    skipped = load_summary(skipped_path)
    deselected = load_summary(deselected_path)

    verdict_ok = (
        skipped.get("strict_reason") == "skipped"
        and int(skipped.get("strict_exit_code_effective") or 0) == 77
        and deselected.get("strict_reason") == "deselected"
        and int(deselected.get("strict_exit_code_effective") or 0) == 66
    )

    now = datetime.now(timezone.utc).astimezone()
    generated_at = now.strftime("%Y-%m-%d %H:%M:%S %z")
    stamp = now.strftime("%Y%m%d_%H%M%S")

    lines = [
        "# CI Probe Report",
        "",
        f"generated_at: `{generated_at}`",
        f"verdict: `{'PASS' if verdict_ok else 'FAIL'}`",
        f"source_skipped: `{skipped_path}`",
        f"source_deselected: `{deselected_path}`",
        "",
        fmt_probe_block("Skipped Probe", skipped),
        "",
        fmt_probe_block("Deselected Probe", deselected),
    ]

    report_text = "\n".join(lines) + "\n"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report_text, encoding="utf-8")
    print(f"[ci-probe-report] wrote latest: {output_path}")

    if archive_dir:
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive_path = unique_archive_path(archive_dir, stamp)
        archive_path.write_text(report_text, encoding="utf-8")
        print(f"[ci-probe-report] wrote archive: {archive_path}")

        if history_index:
            write_history_index(
                archive_dir=archive_dir,
                index_path=history_index,
                latest_report_path=output_path,
                generated_at=generated_at,
                max_history=args.max_history,
            )
            print(f"[ci-probe-report] wrote history index: {history_index}")

    print(f"[ci-probe-report] verdict: {'PASS' if verdict_ok else 'FAIL'}")
    return 0 if verdict_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
