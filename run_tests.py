#!/usr/bin/env python3
"""
wechat-analyzer 测试运行脚本（v6.1.0 重构）

用法:
    python run_tests.py              # 全量测试：unittest + pytest 风格用例
    python run_tests.py --quick      # 只跑 unittest 发现路径（跳过重型 e2e）
    python run_tests.py --pytest     # 直接把整个 tests/ 交给 pytest
    python run_tests.py --analyzers  # 只跑分析器测试
    python run_tests.py --predictors # 只跑预测器测试
    python run_tests.py --core       # 只跑核心测试

v6.1.0 修复：
    此前 `_load_top_level_tests()` 把所有 `test_*` 裸函数一律包装成
    `unittest.FunctionTestCase`，导致 test_mcp_e2e.py 里依赖 pytest
    fixture（`client`）/ `@pytest.mark.parametrize` 的 25 个用例全部
    报 TypeError 而非真正执行。现在按签名与 pytest 装饰器识别 pytest
    风格用例，转交 pytest 子进程执行，实现 0 误报、全量真跑。

环境变量:
    PYTHONDONTWRITEBYTECODE=1  测试期间不生成 .pyc（推荐）
"""

import importlib
import inspect
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

# v2.5.0: 测试期间禁用 .pyc 生成（避免上传/打包时混入二进制）
# 注意：运行中改环境变量无效（CPython 只在解释器启动时读一次），必须直接设 sys 标志
sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))


def _cleanup_pyc(verbose: bool = False) -> None:
    """测试结束后清理可能残留的 .pyc（防止环境变量失效）"""
    try:
        count = 0
        for pyc in PROJECT_ROOT.rglob("*.pyc"):
            try:
                pyc.unlink()
                count += 1
            except OSError:
                pass
        for cache_dir in sorted(PROJECT_ROOT.rglob("__pycache__"), reverse=True):
            try:
                if cache_dir.is_dir() and not any(cache_dir.iterdir()):
                    cache_dir.rmdir()
            except OSError:
                pass
        if verbose and count > 0:
            print(f"\n[清理] 删除 {count} 个 .pyc 缓存")
    except Exception:
        pass


def discover_and_run(test_dir: str, pattern: str = "test_*.py") -> unittest.TestSuite:
    """发现并加载 unittest 测试"""
    loader = unittest.TestLoader()
    return loader.discover(test_dir, pattern=pattern, top_level_dir=str(PROJECT_ROOT))


def _is_pytest_function(fn) -> bool:
    """判断一个裸 test_* 函数是否需要 pytest（fixture / parametrize / 标记）。"""
    if getattr(fn, "pytestmark", None):
        return True
    if hasattr(fn, "parametrize") or hasattr(fn, "_pytestfixturefunction"):
        return True
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    required = [
        p for p in sig.parameters.values()
        if p.default is inspect.Parameter.empty and
        p.kind in (inspect.Parameter.POSITIONAL_ONLY,
                   inspect.Parameter.POSITIONAL_OR_KEYWORD,
                   inspect.Parameter.KEYWORD_ONLY)
    ]
    return bool(required)


def _load_top_level_tests() -> tuple:
    """加载 tests/ 顶层裸 test_* 函数，返回 (unittest 套件, 需 pytest 运行的文件集合)。

    只有"无参数、无 pytest 标记"的纯函数才包装为 FunctionTestCase；
    其余交给 pytest 子进程（保留 fixture 与 parametrize 的语义）。
    """
    suite = unittest.TestSuite()
    pytest_files = set()
    for py in sorted((PROJECT_ROOT / "tests").glob("test_*.py")):
        if not py.is_file():
            continue
        module_name = f"tests.{py.stem}"
        try:
            module = importlib.import_module(module_name)
        except Exception as e:  # 单个测试文件损坏不应拖垮全量测试
            print(f"[警告] 无法导入顶层测试 {module_name}: {e}")
            continue
        loaded = 0
        skipped = 0
        for name in sorted(dir(module)):
            if not name.startswith("test_"):
                continue
            obj = getattr(module, name)
            if not callable(obj):
                continue
            if _is_pytest_function(obj):
                pytest_files.add(str(py))
                skipped += 1
                continue
            suite.addTest(unittest.FunctionTestCase(obj, description=obj.__doc__ or name))
            loaded += 1
        has_case = any(
            isinstance(obj, type) and issubclass(obj, unittest.TestCase)
            for obj in vars(module).values())
        if loaded == 0 and skipped == 0 and not has_case:
            print(f"[警告] 顶层测试 {module_name} 未发现 test_* 函数")
    return suite, pytest_files


def _run_pytest_files(files: set) -> tuple:
    """用 pytest 运行指定文件，返回 (passed, failed, errors, skipped)。"""
    if not files:
        return 0, 0, 0, 0
    try:
        import pytest  # noqa: F401
    except ImportError:
        print(f"[跳过] 检测到 {len(files)} 个 pytest 风格测试文件，但未安装 pytest；"
              "如需执行请运行 `pip install pytest`")
        return 0, 0, 0, 0

    cmd = [sys.executable, "-m", "pytest", "-q", "--no-header", *sorted(files)]
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    print(f"\n[pytest 风格用例] {', '.join(Path(f).name for f in sorted(files))}")
    proc = subprocess.run(cmd, cwd=str(PROJECT_ROOT), env=env,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    output = (proc.stdout or "") + (proc.stderr or "")
    # 只打印最后的汇总行，避免刷屏；失败时打印完整输出便于定位
    tail = [line for line in output.splitlines() if line.strip()]
    if proc.returncode != 0:
        print("\n".join(tail[-60:]))
    else:
        print("  " + (tail[-1] if tail else "完成"))

    summary = "\n".join(tail[-5:])
    passed = failed = errors = skipped = 0
    m = re.search(r"(\d+) passed", summary)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+) failed", summary)
    if m:
        failed = int(m.group(1))
    m = re.search(r"(\d+) errors?", summary)
    if m:
        errors = int(m.group(1))
    m = re.search(r"(\d+) skipped", summary)
    if m:
        skipped = int(m.group(1))
    if proc.returncode != 0 and not (failed or errors):
        failed = 1  # pytest 集合错误等未计入上述数字的情况
    return passed, failed, errors, skipped


def _count_result(result) -> tuple:
    """统计一个 TestResult：返回 (passed, failed, errors, skipped)"""
    passed = result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)
    return passed, len(result.failures), len(result.errors), len(result.skipped)


def _print_summary(total_passed, total_failed, total_errors, total_skipped):
    print("\n" + "=" * 60)
    print("  测试结果汇总")
    print("=" * 60)
    print(f"  通过: {total_passed}")
    print(f"  失败: {total_failed}")
    print(f"  错误: {total_errors}")
    print(f"  跳过: {total_skipped} (依赖未安装等)")
    print("=" * 60)
    return 1 if (total_failed > 0 or total_errors > 0) else 0


def run_all():
    """运行所有测试（unittest + pytest 风格用例）"""
    from core.version import __version__
    print("=" * 60)
    print(f"  wechat-analyzer v{__version__} 全量测试")
    print("=" * 60)

    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    total_passed = total_failed = total_skipped = total_errors = 0

    print("\n[unittest 测试]")
    suite = discover_and_run(str(PROJECT_ROOT / "tests"))
    result = runner.run(suite)
    p, f, e, s = _count_result(result)
    total_passed += p
    total_failed += f
    total_errors += e
    total_skipped += s

    print("\n[顶层测试]")
    top_suite, pytest_files = _load_top_level_tests()
    result = runner.run(top_suite)
    p, f, e, s = _count_result(result)
    total_passed += p
    total_failed += f
    total_errors += e
    total_skipped += s

    p, f, e, s = _run_pytest_files(pytest_files)
    total_passed += p
    total_failed += f
    total_errors += e
    total_skipped += s

    code = _print_summary(total_passed, total_failed, total_errors, total_skipped)
    _cleanup_pyc()
    return code


def run_quick():
    """快速测试（只跑 unittest 发现路径，跳过 pytest 子进程 e2e）"""
    from core.version import __version__
    print("=" * 60)
    print(f"  wechat-analyzer v{__version__} 快速测试")
    print("=" * 60)

    total_passed = total_failed = total_errors = total_skipped = 0
    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    print("\n[unittest 测试]")
    suite = discover_and_run(str(PROJECT_ROOT / "tests"))
    result = runner.run(suite)
    p, f, e, s = _count_result(result)
    total_passed += p
    total_failed += f
    total_errors += e
    total_skipped += s

    print("\n[顶层测试]")
    top_suite, _pytest_files = _load_top_level_tests()
    result = runner.run(top_suite)
    p, f, e, s = _count_result(result)
    total_passed += p
    total_failed += f
    total_errors += e
    total_skipped += s

    return _print_summary(total_passed, total_failed, total_errors, total_skipped)


def run_specific(test_type: str):
    """运行特定类型测试（按文件名前缀过滤）"""
    valid_types = ["core", "analyzers", "predictors", "rag", "mirofish", "scripts"]
    if test_type not in valid_types:
        print(f"未知类型: {test_type}\n可用: {', '.join(valid_types)}")
        return 1
    print(f"运行 {test_type} 测试...")
    loader = unittest.TestLoader()
    loader.testNamePatterns = [f"tests.test_{test_type}_*"]
    suite = loader.discover(str(PROJECT_ROOT / "tests"), pattern=f"test_{test_type}_*.py",
                            top_level_dir=str(PROJECT_ROOT))
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
    return 1 if (len(result.failures) > 0 or len(result.errors) > 0) else 0


def run_pytest_all():
    """直接把整个 tests/ 目录交给 pytest。"""
    try:
        import pytest  # noqa: F401
    except ImportError:
        print("未安装 pytest，无法使用 --pytest 模式；请运行 pip install pytest")
        return 1
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    code = subprocess.call(
        [sys.executable, "-m", "pytest", "-q", str(PROJECT_ROOT / "tests")],
        cwd=str(PROJECT_ROOT), env=env)
    _cleanup_pyc()
    return code


if __name__ == "__main__":
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "--quick":
            sys.exit(run_quick())
        elif arg == "--pytest":
            sys.exit(run_pytest_all())
        elif arg.startswith("--"):
            sys.exit(run_specific(arg[2:]))
        else:
            print("用法: python run_tests.py [--quick|--pytest|--core|--analyzers|--predictors|--rag|--mirofish|--scripts]")
            sys.exit(1)
    else:
        sys.exit(run_all())
