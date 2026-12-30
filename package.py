#!/usr/bin/env python3
"""
wechat-analyzer 上传友好打包脚本（v6.1.0 加固）

用途：把 wechat-analyzer 目录打包成 .zip 供上传/分享用，
      自动排除禁止/不需要的文件：
      - .pyc / __pycache__ / .pytest_cache
      - .gitignore / .env / *.local
      - .docx / .doc / .pdf / .pptx / .xlsx / .xls (测试导出)
      - .bat / .cmd / .ps1 / .exe / .sh (启动脚本)
      - .log / .tmp / .bak
      - 运行时数据目录（uploads / reports / sessions / ...）
      - *.sqlite / *.db 数据库、聊天截图等二进制产物

保留全部必要资源：SKILL.md、config.json、core/、analyzers/
（含词表）、predictors/、rag/、mirofish/、scripts/、templates/、
references/、tests/、requirements*.txt、clean.py、run_tests.py 等。
注意：Skill 平台不允许上传 LICENSE 等无扩展名文件，打包时自动排除。

用法：
    python package.py                          # 打包到 dist/wechat-analyzer.zip
    python package.py --output ../wa-v6.1.0.zip # 自定义输出路径
    python package.py --list                   # 预览打包清单
    python package.py --verify <zip>           # 校验已有 zip 是否可直接交付
"""

import argparse
import fnmatch
import sys
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = PROJECT_ROOT / "dist" / "wechat-analyzer.zip"

# Skill 平台仅支持两级目录结构（根目录 / 一级子目录 / 文件）。
MAX_SUBDIR_DEPTH = 1

# 解压后可直接使用的必需文件
REQUIRED_FILES = (
    "SKILL.md",
    "config.json",
    "README.md",
    "requirements.txt",
    "mcp_server.py",
    "clean.py",
    "run_tests.py",
    "core/version.py",
    "core/config.py",
    "core/engine.py",
    "core/message.py",
    "analyzers/__init__.py",
    "analyzers/lexicon_topic_fallback.txt",
    "scripts/main.py",
    "scripts/batch_analyzer.py",
    "templates/mcp-config.json",
    "references/INDEX.md",
)

EXCLUDED_DIRS = {
    "__pycache__", ".pytest_cache", ".cache", ".git", ".claude",
    ".vscode", ".idea", "venv", ".venv", "env", "htmlcov",
    "dist", "build", "*.egg-info",
    # 运行时数据（包含用户聊天记录，不应打包）
    "uploads", "reports", "sessions", "scrape_cache",
    "sentiment_snapshots", "sentiment_exports", "vector_store",
    "models", "screenshots", "charts", "generated_reports",
    "profiles", "batch",
}

EXCLUDED_FILES = {
    ".gitignore", ".env", ".env.local", ".env.*.local",
    "api_keys.json", "config.json.bak",
    # Skill 平台不允许 LICENSE（无扩展名）等文件类型
    "LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "NOTICE",
}

EXCLUDED_PATTERNS = [
    "*.pyc", "*.pyo", "*.pyd", "*.py[cod]",
    "*.docx", "*.doc", "*.pdf", "*.pptx", "*.ppt", "*.xlsx", "*.xls",
    "*.bat", "*.cmd", "*.ps1", "*.exe", "*.sh",
    "*.log", "*.tmp", "*.bak", "*.swp", "*.swo",
    "*.sqlite", "*.db", "*.sqlite3", "*.db-wal", "*.db-shm",
    "Thumbs.db", "desktop.ini", ".DS_Store",
    "*.egg", "*.egg-info",
    "*.png", "*.jpg", "*.jpeg", "*.gif",  # 聊天截图等
]

_FORBIDDEN_SUFFIXES = (
    ".pyc", ".pyo", ".docx", ".doc", ".pdf", ".pptx", ".ppt",
    ".xlsx", ".xls", ".exe", ".bat", ".cmd", ".ps1", ".sh",
    ".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm", ".env",
)


def _should_exclude(path: Path, include_gitignore: bool, include_data: bool) -> tuple:
    """判断路径是否应排除，返回 (是否排除, 原因)"""
    rel = path.relative_to(PROJECT_ROOT)
    parts = rel.parts

    for part in parts:
        if part in EXCLUDED_DIRS:
            return True, f"目录 {part}"
        if part.startswith("."):
            return True, f"隐藏目录 {part}"

    if not include_data and parts and parts[0] == "data":
        return True, "运行时数据 data/"

    name = path.name
    if name in (".gitignore", "gitignore_rules.txt") and not include_gitignore:
        return True, "gitignore"
    if name in EXCLUDED_FILES:
        return True, name
    for pattern in EXCLUDED_PATTERNS:
        if fnmatch.fnmatch(name, pattern):
            return True, pattern
    return False, ""


def find_depth_violations():
    """返回层级超限的目录（根目录下嵌套超过一层）。"""
    violations = []
    for path in sorted(PROJECT_ROOT.rglob("*")):
        if not path.is_dir():
            continue
        rel = path.relative_to(PROJECT_ROOT)
        parts = rel.parts
        if any(p in EXCLUDED_DIRS or p.startswith(".") for p in parts):
            continue
        if len(parts) > MAX_SUBDIR_DEPTH:
            violations.append(rel)
    return violations


def collect_files(include_gitignore: bool, include_data: bool):
    """遍历目录，收集要打包的文件路径（带排除原因）"""
    files = []
    excluded_count = 0
    excluded_summary: dict = {}

    for path in sorted(PROJECT_ROOT.rglob("*")):
        if path == PROJECT_ROOT or "dist" in path.parts or path.is_dir():
            continue
        excluded, reason = _should_exclude(path, include_gitignore, include_data)
        if excluded:
            excluded_count += 1
            excluded_summary[reason] = excluded_summary.get(reason, 0) + 1
            continue
        files.append((path, path.relative_to(PROJECT_ROOT).as_posix()))

    return files, excluded_count, excluded_summary


def verify_zip(zip_path: Path) -> tuple:
    """校验 zip 完整性、层级、禁止文件与必需资源，返回 (ok, errors, file_count)。"""
    errors = []
    if not zip_path.is_file():
        return False, [f"文件不存在: {zip_path}"], 0
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad:
                errors.append(f"CRC 校验失败: {bad}")
            names = zf.namelist()
            for name in names:
                if name.startswith("/") or ".." in Path(name).parts:
                    errors.append(f"非法路径: {name}")
                if name.endswith("/"):
                    continue
                depth = len(Path(name).parts) - 1
                if depth > MAX_SUBDIR_DEPTH:
                    errors.append(f"目录层级超限: {name}")
                low = name.lower()
                basename = low.rsplit("/", 1)[-1]
                if low.endswith(_FORBIDDEN_SUFFIXES) or ".gitignore" in low or "gitignore_rules" in low:
                    errors.append(f"禁止文件: {name}")
                if basename in ("license", "license.md", "license.txt", "copying", "notice"):
                    errors.append(f"平台不允许的文件: {name}")
                if "." not in basename:
                    errors.append(f"无扩展名文件（平台可能拒绝）: {name}")
                if "__pycache__" in name or ".git/" in name:
                    errors.append(f"缓存/版本目录: {name}")
            missing = [f for f in REQUIRED_FILES if f not in names]
            if missing:
                errors.append(f"缺少必需资源: {', '.join(missing)}")
            return not errors, errors, len(names)
    except zipfile.BadZipFile as exc:
        return False, [f"zip 文件损坏: {exc}"], 0


def main():
    parser = argparse.ArgumentParser(description="wechat-analyzer 上传友好打包")
    parser.add_argument("--output", "-o", type=str,
                        help=f"输出 zip 路径（默认 {DEFAULT_OUTPUT.relative_to(PROJECT_ROOT)}）")
    parser.add_argument("--include-gitignore", action="store_true", help="包含 .gitignore")
    parser.add_argument("--include-data", action="store_true", help="包含 data/ 运行时数据")
    parser.add_argument("--list", "-l", action="store_true", help="只列出将要打包的文件")
    parser.add_argument("--verify", type=str, metavar="ZIP", help="校验已有 zip 包")
    args = parser.parse_args()

    print("=" * 70)
    print(" wechat-analyzer 上传友好打包 v6.1.0")
    print("=" * 70)
    print(f"项目根: {PROJECT_ROOT}")
    print(f"时间:   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if args.verify:
        ok, errors, count = verify_zip(Path(args.verify))
        print(f"校验对象: {args.verify}（{count} 个条目）")
        if ok:
            print("✅ 校验通过：层级、完整性、必需资源与禁止文件均符合要求")
            return 0
        print(f"❌ 校验失败（{len(errors)} 项）:")
        for err in errors[:30]:
            print(f"    - {err}")
        return 1

    output_path = Path(args.output) if args.output else DEFAULT_OUTPUT
    print(f"输出:   {output_path}")
    print()

    violations = find_depth_violations()
    if violations:
        print("❌ 检测到层级超限的目录，Skill 平台最多支持两级目录结构：")
        for rel in violations[:20]:
            print(f"    - {rel}")
        print("请运行 `python clean.py` 清理缓存，或手动移除嵌套目录后重试。")
        return 1
    print("✅ 目录层级检查通过（≤ 两级）")
    print()

    files, excluded_count, excluded_summary = collect_files(
        args.include_gitignore, args.include_data)
    rel_names = {str(rel) for _, rel in files}
    missing = [f for f in REQUIRED_FILES if f not in rel_names]
    if missing:
        print(f"❌ 缺少必需资源，中止打包: {', '.join(missing)}")
        return 1

    print(f"[收集] {len(files)} 个文件（已排除 {excluded_count} 个）")
    if args.list:
        print("\n── 将要打包 ──")
        for _, rel in files:
            print(f"  + {rel}")
        print("\n── 已排除的类别 ──")
        for reason, count in sorted(excluded_summary.items(), key=lambda x: -x[1]):
            print(f"  - {reason:30s} ×{count}")
        print("\n💡 --list 模式：未实际打包")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for abs_path, rel_path in files:
            zf.write(abs_path, str(rel_path).replace("\\", "/"))

    ok, errors, count = verify_zip(output_path)
    size_mb = output_path.stat().st_size / 1024 / 1024
    print("=" * 70)
    if ok:
        print(f" ✅ 打包完成: {output_path}")
        print(f"    文件数: {count} | 大小: {size_mb:.2f} MB")
        print("    ✅ 二次校验通过：层级、完整性、必需资源、无二进制残留")
    else:
        print(f" ❌ 打包后校验失败（{len(errors)} 项）:")
        for err in errors[:20]:
            print(f"    - {err}")
    print("=" * 70)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
