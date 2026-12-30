"""统一配置加载与访问（v6.1.0 新增）。

v2.x–v6.0.0 里 `scripts/main.py`、`mcp_server.py` 以及各模块各自
`open("config.json")` 或写死默认值，升级时极易出现"CLI 改了、MCP 没改"的漂移。
本模块提供唯一配置入口：

    from core.config import load_config, get_path, is_enabled, safe_config

设计约束：
- 仅依赖标准库，可在任何模块导入期安全调用；
- 配置文件缺失时返回内置安全默认值（隐私优先、LLM 关闭）；
- 配置文件损坏时抛出清晰错误而不是静默吞掉；
- 返回的是深拷贝，调用方修改不会污染默认值或其他调用方；
- `safe_config()` 用于诊断/日志输出，自动脱敏密钥字段。
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"

# 最小安全默认：隐私优先，所有外部请求默认关闭。
DEFAULT_CONFIG: Dict[str, Any] = {
    "version": "6.1.0",
    "analysis": {
        "mbti_enabled": True,
        "bigfive_enabled": True,
        "sentiment_enabled": True,
        "prediction_enabled": True,
        "risk_detection_enabled": True,
        "relationship_enabled": True,
        "group_enabled": True,
        "privacy_scan_enabled": True,
        "topic_enabled": True,
        "inference_enabled": True,
        "interpretation_enabled": True,
    },
    "privacy_scan": {
        "enabled": True,
        "mask_before_llm": True,
        "include_samples": False,
    },
    "privacy": {
        "telemetry": False,
        "external_api": False,
    },
    "llm": {
        "enabled": False,
        "api_key": "",
        "base_url": "",
        "model": "",
        "timeout": 30,
    },
    "ai_insight": {
        "enabled": True,
        "attach_to_cli": False,
    },
    "session_memory": {
        "enabled": True,
        "max_snapshots": 50,
    },
    "mcp_server": {"enabled": True},
    "rag": {"enabled": True},
    "mirofish": {"enabled": False},
    "web_server": {"host": "127.0.0.1"},
}

_SENSITIVE_KEYS = frozenset({
    "api_key", "llm_api_key", "zep_api_key", "token", "secret",
    "password", "access_key", "authorization",
})


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """合并两个字典；嵌套字典逐层合并，其余覆盖。"""
    merged = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_config(path: Optional[str | Path] = None) -> Dict[str, Any]:
    """加载配置并与安全默认值合并。

    Args:
        path: 可选配置文件路径；默认使用技能根目录的 config.json。

    Returns:
        新的配置字典（深拷贝，可安全修改）。

    Raises:
        ValueError: 配置文件不是合法 JSON 或顶层不是对象。
    """
    target = Path(path) if path is not None else CONFIG_PATH
    if not target.is_file():
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(target, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ValueError(f"配置文件 {target} JSON 格式错误（第 {exc.lineno} 行）: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"配置文件 {target} 顶层必须是 JSON 对象")
    return _deep_merge(DEFAULT_CONFIG, data)


def get_path(config: Dict[str, Any], dotted: str, default: Any = None) -> Any:
    """按 `a.b.c` 读取嵌套配置；任一层缺失返回 default。"""
    node: Any = config or {}
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def is_enabled(config: Dict[str, Any], dotted: str, default: bool = False) -> bool:
    """读取布尔开关；兼容 "true"/"false"/"0"/"1" 字符串。"""
    value = get_path(config, dotted, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return default


def safe_config(config: Dict[str, Any], keys: Iterable[str] = _SENSITIVE_KEYS) -> Dict[str, Any]:
    """返回脱敏后的配置副本，供诊断输出/日志使用。"""
    sensitive = set(keys)

    def _scrub(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: ("***" if k.lower() in sensitive and v else _scrub(v))
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [_scrub(v) for v in obj]
        return obj

    return _scrub(copy.deepcopy(config or {}))


def config_version(config: Dict[str, Any]) -> str:
    """读取配置中声明的版本号；与 core.version.__version__ 对账用。"""
    return str(get_path(config, "version", "") or "")
