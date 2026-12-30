"""统一分析执行引擎（v6.1.0 新增）。

此前 CLI（`scripts/main.py::_run_v2_analysis`）与 MCP（`mcp_server.py::_analyze_chat_text`）
各自实现"解析 → 建注册中心 → 跑分析器 → to_dict"的流水线，两侧口径一旦改动就
容易分叉。本模块把这条链路收敛到一处，供 CLI、MCP、批量分析与外部脚本共用：

    from core.engine import analyze_text, analyze_messages, validate_chat_text

    bundle = analyze_text("我: 你好\\n对方: 嗨")
    print(bundle.to_dict())

设计原则：
- 纯标准库 + 项目内模块，导入无副作用；
- 解析优先走 MultiSourceImporter（多平台/时间戳/跨行合并），失败时降级最简行解析；
- 分析器单个失败不会中断整体，错误统一收敛在 `bundle.errors`；
- 输出不含原始聊天正文的 meta，可直接用于快照/批量摘要。
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.config import get_path, is_enabled, load_config
from core.version import __version__

# 最简行解析兜底正则（`发送者: 内容`，兼容行首时间戳）
_SIMPLE_LINE = re.compile(
    r"^\s*(?:[\[【]?\s*(?P<time>\d{1,2}:\d{2}(?::\d{2})?)"
    r"|(?P<datetime>\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?\s*\d{1,2}:\d{2}(?::\d{2})?))?"
    r"\s*[\]】]?\s*(?P<sender>[^:：]{1,40}?)\s*[::]\s*(?P<content>.+)$"
)


@dataclass
class AnalysisBundle:
    """一次完整分析的产物。"""

    messages: List[Any] = field(default_factory=list)
    results: Dict[str, Any] = field(default_factory=dict)
    meta: Dict[str, Any] = field(default_factory=dict)
    version: str = __version__
    errors: Dict[str, str] = field(default_factory=dict)
    elapsed_seconds: float = 0.0
    generated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def result_dicts(self) -> Dict[str, Dict[str, Any]]:
        """把 AnalysisResult 归一为可 JSON 序列化的字典。"""
        return {
            name: (result.to_dict() if hasattr(result, "to_dict") else result)
            for name, result in self.results.items()
        }

    def to_dict(self) -> Dict[str, Any]:
        """导出为完整 JSON 载荷（不含聊天正文）。"""
        return {
            "version": self.version,
            "generated_at": self.generated_at,
            "meta": dict(self.meta),
            "results": self.result_dicts(),
            "errors": dict(self.errors),
            "elapsed_seconds": round(self.elapsed_seconds, 4),
        }


def validate_chat_text(text: Any) -> Tuple[bool, str]:
    """输入前置校验：空输入直接拒绝，避免产生"标题齐全、正文全空"的报告。"""
    if not isinstance(text, str) or not text.strip():
        return False, "聊天内容为空，请粘贴或输入聊天记录后再分析"
    if len(text.strip()) < 4:
        return False, "聊天内容过短，至少需要一条完整消息"
    return True, ""


def _parse_simple_lines(text: str) -> List[Any]:
    """兜底行解析：仅认 `发送者: 内容`，无导入器时使用。"""
    from core.message import Message, MessageType, SenderRole
    from core.utils import parse_timestamp

    messages: List[Any] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = _SIMPLE_LINE.match(line)
        if match:
            sender = (match.group("sender") or "").strip()
            content = (match.group("content") or "").strip()
            raw_time = match.group("datetime") or match.group("time")
            low = sender.lower()
            if low in ("self", "我"):
                role = SenderRole.SELF
            elif low in ("other", "对方", "ta", "他", "她"):
                role = SenderRole.OTHER
            else:
                role = SenderRole.UNKNOWN
            timestamp = parse_timestamp(raw_time) if raw_time else None
            messages.append(Message(
                sender=sender,
                content=content,
                timestamp=timestamp,
                message_type=MessageType.TEXT,
                raw=line,
                metadata={
                    "role": role.value if hasattr(role, "value") else str(role),
                    "timestamp_raw": raw_time or "",
                },
            ))
        elif messages:
            # 续行追加到上一条，避免长消息被拆成无发送者的碎片
            messages[-1].content += "\n" + line
            messages[-1].raw += "\n" + line
    return messages


def parse_chat_text(text: str, platform: str = "auto") -> Tuple[List[Any], Dict[str, Any]]:
    """解析聊天文本，返回 (Message 列表, 解析元信息)。

    meta 固定包含 detected_platform / parser / with_timestamp，
    与 v5.0.0 的 MCP 口径保持兼容。
    """
    meta: Dict[str, Any] = {
        "detected_platform": platform or "auto",
        "parser": "simple_lines",
        "with_timestamp": 0,
    }
    ok, _reason = validate_chat_text(text)
    if not ok:
        return [], meta

    try:
        from scripts.data_source_importer import MultiSourceImporter
        importer = MultiSourceImporter()
        result = importer.import_text(text, platform=platform)
        if result.success and result.messages:
            messages = importer.to_core_messages(result.messages)
            if messages:
                meta["detected_platform"] = (result.metadata or {}).get(
                    "detected_platform", meta["detected_platform"])
                meta["parser"] = "multi_source"
                meta["with_timestamp"] = sum(
                    1 for m in messages if getattr(m, "timestamp", None) is not None)
                return messages, meta
    except Exception:  # noqa: BLE001 - 导入器异常必须降级，不能中断分析
        pass

    messages = _parse_simple_lines(text)
    meta["detected_platform"] = "simple" if platform in (None, "auto") else platform
    meta["with_timestamp"] = sum(
        1 for m in messages if getattr(m, "timestamp", None) is not None)
    return messages, meta


def message_meta(messages: List[Any]) -> Dict[str, Any]:
    """统一消息统计口径（与 scripts.report_exporters.message_meta 一致）。"""
    try:
        from scripts.report_exporters import message_meta as _message_meta
        return _message_meta(messages)
    except ImportError:  # pragma: no cover
        messages = list(messages or [])
        return {
            "total_messages": len(messages),
            "self_messages": sum(1 for m in messages if m.is_self()),
            "other_messages": sum(1 for m in messages if m.is_other()),
            "participants": len({m.sender for m in messages if m.sender}),
        }


def analyze_messages(
    messages: List[Any],
    config: Optional[Dict[str, Any]] = None,
    progress_callback: Optional[Callable] = None,
    registry: Optional[Any] = None,
    analyzer_kwargs: Optional[Dict[str, Dict[str, Any]]] = None,
) -> AnalysisBundle:
    """运行全部已注册分析器，返回 AnalysisBundle。"""
    start = time.time()
    cfg = config if config is not None else load_config()
    messages = list(messages or [])
    if not messages:
        return AnalysisBundle(
            messages=[], meta=message_meta([]),
            elapsed_seconds=time.time() - start,
        )

    if registry is None:
        from analyzers import create_default_registry
        registry = create_default_registry(cfg)

    results = registry.run_all(
        messages,
        progress_callback=progress_callback,
        analyzer_kwargs=analyzer_kwargs,
    )
    errors = {
        name: str((res.details or {}).get("error", ""))
        for name, res in results.items()
        if hasattr(res, "details") and isinstance(res.details, dict) and "error" in res.details
    }
    meta = message_meta(messages)
    meta["analyzers_registered"] = len(registry.list())
    return AnalysisBundle(
        messages=messages,
        results=results,
        meta=meta,
        errors=errors,
        elapsed_seconds=time.time() - start,
    )


def analyze_text(
    text: str,
    platform: str = "auto",
    config: Optional[Dict[str, Any]] = None,
    progress_callback: Optional[Callable] = None,
    registry: Optional[Any] = None,
) -> AnalysisBundle:
    """一步完成"解析 → 分析"，返回 AnalysisBundle。"""
    messages, parse_meta = parse_chat_text(text, platform)
    bundle = analyze_messages(messages, config=config,
                              progress_callback=progress_callback,
                              registry=registry)
    bundle.meta.update(parse_meta)
    return bundle


def describe_capabilities(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """自描述当前引擎能力（供 doctor / MCP / 外部集成方查询）。"""
    cfg = config if config is not None else load_config()
    from analyzers import create_default_registry
    registry = create_default_registry(cfg)
    from core.data_paths import resolve_data_dir
    return {
        "version": __version__,
        "analyzers": registry.describe(),
        "analyzer_count": len(registry.list()),
        "data_dir": str(resolve_data_dir()),
        "privacy": {
            "telemetry": is_enabled(cfg, "privacy.telemetry", False),
            "external_api": is_enabled(cfg, "privacy.external_api", False),
            "mask_before_llm": is_enabled(cfg, "privacy_scan.mask_before_llm", True),
        },
        "llm_enabled": is_enabled(cfg, "llm.enabled", False),
        "batch": {
            "enabled": is_enabled(cfg, "analysis.batch_enabled", True),
            "max_files": int(get_path(cfg, "batch.max_files", 50) or 50),
        },
    }
