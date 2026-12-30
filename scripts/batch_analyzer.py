#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量聊天分析与跨文件指标对比（v6.1.0 新增）。

一次分析多份聊天导出文件，输出：
- 逐文件报告（Markdown / CSV / HTML / JSON，按需选择）；
- 一份聚合摘要（batch_summary.json + batch_summary.md），只含指标数值与
  高频主题词，不含聊天正文与参与人昵称；
- 跨文件对比：平均关系健康度、情感分布、风险等级分布、隐私命中总数、
  MBTI 分布、高频主题与数据质量提示。

隐私约束：所有计算在本机完成；产物默认落在 resolve_data_dir()/batch，
不写入技能包；摘要不落聊天原文。

用法：
    from scripts.batch_analyzer import run_batch
    summary = run_batch(["chat_a.txt", "chat_b.txt"], formats=("json", "markdown"))
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

if not __package__:  # 支持 python scripts/batch_analyzer.py 直跑
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import get_path, load_config
from core.data_paths import resolve_data_dir
from core.engine import analyze_text
from core.utils import read_text_auto
from core.version import __version__

MAX_FILE_BYTES = 2 * 1024 * 1024  # 单文件上限 2MB，避免误读整库
SUPPORTED_EXTENSIONS = frozenset({".txt", ".csv", ".json", ".jsonl", ".html", ".htm", ".md"})
DEFAULT_PATTERN = "*.txt"
DEFAULT_MAX_FILES = 50
VALID_FORMATS = frozenset({"json", "markdown", "md", "csv", "html"})
DISCLAIMER = "分析结果仅供参考，不是专业评估；隐私扫描为正则识别，不保证查全。"


# ============================================================================
# 文件发现与读取
# ============================================================================

def discover_chat_files(inputs: Sequence[str | Path],
                        pattern: str = DEFAULT_PATTERN,
                        max_files: int = DEFAULT_MAX_FILES) -> Tuple[List[Path], List[str]]:
    """展开文件/目录输入，返回 (去重后的文件列表, 警告列表)。"""
    found: List[Path] = []
    seen = set()
    warnings: List[str] = []
    for raw in inputs or []:
        path = Path(str(raw)).expanduser()
        if not path.exists():
            warnings.append(f"路径不存在，已跳过: {path}")
            continue
        if path.is_file():
            candidates = [path]
        elif path.is_dir():
            candidates = sorted(p for p in path.glob(pattern)
                                if p.is_file() and not p.name.startswith("."))
            if not candidates:
                warnings.append(f"目录 {path} 下未匹配到 {pattern}")
        else:
            warnings.append(f"不是普通文件或目录，已跳过: {path}")
            continue
        for cand in candidates:
            resolved = cand.resolve()
            if resolved in seen:
                continue
            if resolved.suffix.lower() not in SUPPORTED_EXTENSIONS:
                warnings.append(f"不支持的扩展名，已跳过: {cand}")
                continue
            seen.add(resolved)
            found.append(cand)

    if len(found) > max_files:
        warnings.append(f"文件数 {len(found)} 超过上限 {max_files}，仅处理前 {max_files} 个")
        found = found[:max_files]
    return found, warnings


def read_chat_file(path: str | Path) -> Tuple[str, str]:
    """读取聊天文件并自动识别编码，返回 (文本, 编码)。"""
    p = Path(path)
    if p.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"文件超过 {MAX_FILE_BYTES // 1024 // 1024}MB 上限，请拆分后分析")
    return read_text_auto(p)


# ============================================================================
# 单文件分析
# ============================================================================

def _safe_num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _extract_metrics(result_dicts: Dict[str, Dict[str, Any]],
                     errors: Dict[str, str]) -> Dict[str, Any]:
    """把分析结果压成可对比的标量指标（不落正文）。"""
    mbti = (result_dicts.get("mbti") or {}).get("details") or {}
    sent = (result_dicts.get("sentiment") or {}).get("details") or {}
    rel = (result_dicts.get("relationship") or {}).get("details") or {}
    risk = (result_dicts.get("risk") or {}).get("details") or {}
    priv = (result_dicts.get("privacy") or {}).get("details") or {}
    grp = (result_dicts.get("group") or {}).get("details") or {}
    topic = (result_dicts.get("topic") or {}).get("details") or {}

    keywords = [str(k.get("word", "")) for k in (topic.get("keywords") or [])
                if isinstance(k, dict) and k.get("word")]
    return {
        "mbti_type": mbti.get("type", ""),
        "mbti_confidence": _safe_num((result_dicts.get("mbti") or {}).get("confidence")),
        "sentiment_positive": _safe_num(sent.get("positive")),
        "sentiment_negative": _safe_num(sent.get("negative")),
        "sentiment_trend": sent.get("trend", ""),
        "relationship_health": _safe_num(rel.get("health_score")),
        "relationship_grade": rel.get("grade_label", ""),
        "risk_level": risk.get("overall_level", "low"),
        "risk_score": _safe_num(risk.get("risk_score")),
        "privacy_level": priv.get("level", "none"),
        "privacy_hits": int(_safe_num(priv.get("total_hits"))),
        "group_is_group": bool(grp.get("is_group")),
        "group_members": int(_safe_num(grp.get("member_count"))),
        "topic_primary": topic.get("primary_topic", ""),
        "topic_keywords": keywords[:8],
        "analyzers_run": len(result_dicts),
        "failed_analyzers": sorted(errors.keys()),
    }


def _analyze_content(path: Path, cfg: Dict[str, Any],
                     platform: str = "auto") -> Tuple[Dict[str, Any], Optional[Any]]:
    """读取并分析一个文件，返回 (指标记录, AnalysisBundle 或 None)。"""
    try:
        text, encoding = read_chat_file(path)
        bundle = analyze_text(text, platform=platform, config=cfg)
        if not bundle.messages:
            return {
                "name": path.name, "path": str(path), "encoding": encoding,
                "status": "error", "error": "未解析出有效消息（请检查导出格式）",
                "meta": {}, "parse": {}, "metrics": {},
            }, None
        return {
            "name": path.name, "path": str(path), "encoding": encoding,
            "status": "ok", "error": "",
            "meta": bundle.meta,
            "parse": {k: bundle.meta.get(k) for k in
                      ("detected_platform", "parser", "with_timestamp")},
            "metrics": _extract_metrics(bundle.result_dicts(), bundle.errors),
        }, bundle
    except Exception as exc:  # noqa: BLE001 - 单文件失败不能中断整批
        return {
            "name": path.name, "path": str(path), "encoding": "",
            "status": "error", "error": str(exc)[:240],
            "meta": {}, "parse": {}, "metrics": {},
        }, None


def analyze_file(path: str | Path,
                 config: Optional[Dict[str, Any]] = None,
                 platform: str = "auto") -> Dict[str, Any]:
    """分析单个文件，返回指标记录（不含正文）。"""
    cfg = config if config is not None else load_config()
    record, _bundle = _analyze_content(Path(path), cfg, platform)
    return record


# ============================================================================
# 跨文件聚合
# ============================================================================

def summarize(records: Sequence[Dict[str, Any]],
              warnings: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """把逐文件记录聚合成跨文件对比摘要（仅指标，无正文）。"""
    ok = [r for r in records if r.get("status") == "ok"]
    failed = [r for r in records if r.get("status") != "ok"]
    metrics_list = [r.get("metrics") or {} for r in ok]

    def _avg(field: str, count: int = 0) -> float:
        vals = [_safe_num(m.get(field)) for m in metrics_list if m.get(field) is not None]
        return round(sum(vals) / len(vals), count) if vals else 0.0

    risk_counts = Counter(str(m.get("risk_level") or "low").lower() for m in metrics_list)
    mbti_counts = Counter(str(m.get("mbti_type") or "").upper() for m in metrics_list
                          if m.get("mbti_type"))
    topic_counts = Counter(str(m.get("topic_primary") or "") for m in metrics_list
                           if m.get("topic_primary"))
    keyword_counts = Counter()
    for m in metrics_list:
        for word in (m.get("topic_keywords") or []):
            keyword_counts[str(word)] += 1

    total_messages = sum(int((r.get("meta") or {}).get("total_messages", 0)) for r in ok)
    highlights: List[str] = []
    if ok:
        by_risk = max(ok, key=lambda r: _safe_num((r.get("metrics") or {}).get("risk_score")))
        if _safe_num((by_risk.get("metrics") or {}).get("risk_score")) > 0:
            highlights.append(f"风险分最高：{by_risk['name']} "
                              f"({_safe_num((by_risk.get('metrics') or {}).get('risk_score')):.1f})")
        by_privacy = max(ok, key=lambda r: int((r.get("metrics") or {}).get("privacy_hits", 0)))
        hits = int((by_privacy.get("metrics") or {}).get("privacy_hits", 0))
        if hits > 0:
            highlights.append(f"隐私命中最多：{by_privacy['name']}（{hits} 处）")
        by_msgs = max(ok, key=lambda r: int((r.get("meta") or {}).get("total_messages", 0)))
        highlights.append(
            f"消息量最大：{by_msgs['name']}"
            f"（{int((by_msgs.get('meta') or {}).get('total_messages', 0))} 条）")
    if failed:
        highlights.append(f"{len(failed)} 个文件分析失败，详见 records")

    return {
        "version": __version__,
        "generated_at": datetime.now().isoformat(),
        "disclaimer": DISCLAIMER,
        "summary": {
            "files_total": len(records),
            "files_ok": len(ok),
            "files_failed": len(failed),
            "messages_total": total_messages,
            "messages_avg": round(total_messages / len(ok), 1) if ok else 0.0,
            "avg_relationship_health": _avg("relationship_health", 1),
            "avg_sentiment_positive": _avg("sentiment_positive", 1),
            "avg_sentiment_negative": _avg("sentiment_negative", 1),
            "total_privacy_hits": sum(int(m.get("privacy_hits", 0)) for m in metrics_list),
            "risk_level_counts": dict(risk_counts),
            "mbti_distribution": dict(mbti_counts.most_common()),
            "top_topics": dict(topic_counts.most_common(8)),
            "top_keywords": dict(keyword_counts.most_common(15)),
            "highlights": highlights,
        },
        "warnings": list(warnings or []),
        "records": list(records),
    }


def to_markdown(summary: Dict[str, Any]) -> str:
    """把聚合摘要渲染成 Markdown（可直接粘进周报/飞书）。"""
    s = summary.get("summary") or {}
    lines = [
        f"# 批量聊天分析摘要 v{summary.get('version', __version__)}",
        "",
        f"> 生成时间：{summary.get('generated_at', '')}",
        "",
        "## 总览",
        "",
        "| 指标 | 取值 |",
        "| --- | --- |",
        f"| 文件总数 / 成功 / 失败 | {s.get('files_total', 0)} / {s.get('files_ok', 0)} / {s.get('files_failed', 0)} |",
        f"| 消息总数 / 均值 | {s.get('messages_total', 0)} / {s.get('messages_avg', 0)} |",
        f"| 平均关系健康度 | {s.get('avg_relationship_health', 0)} |",
        f"| 平均正面 / 负面占比 | {s.get('avg_sentiment_positive', 0)}% / {s.get('avg_sentiment_negative', 0)}% |",
        f"| 隐私命中总数 | {s.get('total_privacy_hits', 0)} |",
        "",
    ]
    if s.get("highlights"):
        lines += ["## 关键发现", ""]
        lines += [f"- {h}" for h in s["highlights"]]
        lines.append("")
    if s.get("risk_level_counts"):
        lines += ["## 风险等级分布", "",
                  "| 等级 | 文件数 |", "| --- | --- |"]
        lines += [f"| {k} | {v} |" for k, v in s["risk_level_counts"].items()]
        lines.append("")
    if s.get("top_topics"):
        lines += ["## 高频主题", "",
                  "- " + "、".join(f"{k}({v})" for k, v in s["top_topics"].items())]
        lines.append("")
    lines += ["## 逐文件明细", "",
              "| 文件 | 状态 | 消息数 | MBTI | 关系健康度 | 风险分 | 隐私命中 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for rec in summary.get("records", []):
        m = rec.get("metrics") or {}
        meta = rec.get("meta") or {}
        lines.append(
            f"| {rec.get('name', '')} | {rec.get('status', '')} | "
            f"{meta.get('total_messages', 0)} | {m.get('mbti_type', '') or '—'} | "
            f"{m.get('relationship_health', 0)} | {m.get('risk_score', 0)} | "
            f"{m.get('privacy_hits', 0)} |")
    if summary.get("warnings"):
        lines += ["", "## 处理提示", ""]
        lines += [f"- {w}" for w in summary["warnings"]]
    lines += ["", "---", "", DISCLAIMER]
    return "\n".join(lines) + "\n"


# ============================================================================
# 主流程
# ============================================================================

def _write_text(path: Path, text: str, encoding: str = "utf-8") -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding=encoding)
    return str(path)


def run_batch(inputs: Sequence[str | Path],
              config: Optional[Dict[str, Any]] = None,
              output_dir: Optional[str | Path] = None,
              formats: Sequence[str] = ("json",),
              pattern: str = DEFAULT_PATTERN,
              max_files: Optional[int] = None,
              platform: str = "auto") -> Dict[str, Any]:
    """批量分析并落盘报告；返回聚合摘要（含输出路径清单）。"""
    cfg = config if config is not None else load_config()
    limit = int(max_files if max_files is not None
                else get_path(cfg, "batch.max_files", DEFAULT_MAX_FILES))
    files, warnings = discover_chat_files(inputs, pattern=pattern, max_files=limit)
    out_dir = Path(output_dir) if output_dir else resolve_data_dir() / "batch"
    out_dir.mkdir(parents=True, exist_ok=True)

    fmt_set = {str(f).lower() for f in (formats or ("json",))}
    unknown = fmt_set - VALID_FORMATS
    if unknown:
        raise ValueError(f"不支持的输出格式: {sorted(unknown)}（可用：{', '.join(sorted(VALID_FORMATS))}）")

    records: List[Dict[str, Any]] = []
    outputs: Dict[str, Any] = {}
    for path in files:
        record, bundle = _analyze_content(path, cfg, platform)
        records.append(record)
        if bundle is None:
            continue

        stem = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in path.stem) or "chat"
        per_file: Dict[str, str] = {}
        results = bundle.result_dicts()
        if fmt_set & {"json"}:
            per_file["json"] = _write_text(
                out_dir / f"{stem}_result.json",
                json.dumps(bundle.to_dict(), ensure_ascii=False, indent=2))
        if fmt_set & {"markdown", "md"}:
            from scripts.report_exporters import to_markdown as _to_md
            per_file["markdown"] = _write_text(
                out_dir / f"{stem}_report.md", _to_md(results, bundle.meta))
        if fmt_set & {"csv"}:
            from scripts.report_exporters import to_csv_text
            per_file["csv"] = _write_text(
                out_dir / f"{stem}_metrics.csv", to_csv_text(results, bundle.meta),
                encoding="utf-8-sig")
        if "html" in fmt_set:
            from scripts.v2_report_generator import V2ReportGenerator
            per_file["html"] = V2ReportGenerator(cfg).generate(
                results=results, meta=bundle.meta,
                output_path=str(out_dir / f"{stem}_report.html"))
        outputs[path.name] = per_file

    summary = summarize(records, warnings)
    summary["output_dir"] = str(out_dir)
    summary["outputs"] = outputs
    summary["formats"] = sorted(fmt_set)

    summary["summary_path"] = _write_text(
        out_dir / "batch_summary.json",
        json.dumps({k: v for k, v in summary.items() if k != "outputs"},
                   ensure_ascii=False, indent=2))
    summary["summary_markdown_path"] = _write_text(
        out_dir / "batch_summary.md", to_markdown(summary))
    outputs["_aggregate"] = {
        "json": summary["summary_path"],
        "markdown": summary["summary_markdown_path"],
    }
    return summary


def cmd_batch(args: argparse.Namespace, config: Optional[Dict[str, Any]] = None) -> int:
    """CLI `analyze-batch` 命令实现。"""
    cfg = config if config is not None else load_config()
    inputs = list(getattr(args, "input", []) or [])
    if getattr(args, "glob", None):
        inputs.extend(str(getattr(args, "glob")))
    if not inputs:
        inputs = [str(Path.cwd())]
    formats = tuple(getattr(args, "format", None) or ("json",))
    summary = run_batch(
        inputs, config=cfg,
        output_dir=getattr(args, "output_dir", None),
        formats=formats,
        pattern=getattr(args, "pattern", DEFAULT_PATTERN),
        max_files=getattr(args, "max_files", None),
        platform=getattr(args, "platform", "auto"),
    )
    s = summary["summary"]
    print(f"批量分析完成：{s['files_ok']}/{s['files_total']} 个文件成功，"
          f"共 {s['messages_total']} 条消息")
    print(f"平均关系健康度 {s['avg_relationship_health']} | "
          f"平均正面/负面 {s['avg_sentiment_positive']}%/{s['avg_sentiment_negative']}% | "
          f"隐私命中 {s['total_privacy_hits']}")
    for h in s.get("highlights", []):
        print(f"  · {h}")
    for w in summary.get("warnings", []):
        print(f"  ⚠ {w}")
    print(f"聚合摘要: {summary['summary_markdown_path']}")
    print(f"JSON 摘要: {summary['summary_path']}")
    print("提示：" + DISCLAIMER)
    return 0 if s["files_failed"] == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="批量分析聊天记录并生成跨文件对比摘要")
    parser.add_argument("input", nargs="*", help="聊天文件或目录（可多个；省略时扫描当前目录）")
    parser.add_argument("--glob", help="补充一个目录路径")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN, help=f"目录匹配模式（默认 {DEFAULT_PATTERN}）")
    parser.add_argument("--format", nargs="+", default=["json"],
                        choices=sorted(VALID_FORMATS), help="逐文件报告格式")
    parser.add_argument("--output-dir", help="输出目录（默认运行时数据目录/batch）")
    parser.add_argument("--max-files", type=int, help="最大文件数")
    parser.add_argument("--platform", default="auto", help="导入平台，默认 auto")
    return cmd_batch(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
