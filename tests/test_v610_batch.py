"""v6.1.0 批量分析 / MCP 工具 / 打包加固回归测试。"""

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.batch_analyzer import (discover_chat_files, run_batch, summarize,
                                    to_markdown, VALID_FORMATS)
from core.config import load_config
from core.version import __version__

SAMPLE_A = "\n".join([
    "我: 今天终于把方案交了，感觉轻松不少",
    "对方: 太好了，周末去吃点好的庆祝一下吧",
    "我: 好呀，上次那家火锅还不错",
    "对方: 我订位子，顺便聊聊下个月的项目安排",
])
SAMPLE_B = "\n".join([
    "我: 这周加班太多了，压力有点大",
    "对方: 先别急，把任务列出来我们一项项拆",
    "我: 嗯，希望这周末能缓一缓",
    "对方: 周末先好好休息，电话 13812345678 有事再联系",
])


class TestBatchAnalyzer(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "chat_a.txt").write_text(SAMPLE_A, encoding="utf-8")
        (self.root / "chat_b.txt").write_text(SAMPLE_B, encoding="utf-8")
        (self.root / "notes.pdf").write_text("binary", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_discover_files(self):
        files, _ = discover_chat_files([str(self.root)])
        self.assertEqual([p.name for p in files], ["chat_a.txt", "chat_b.txt"])
        files2, _ = discover_chat_files([str(self.root), str(self.root / "chat_a.txt")])
        self.assertEqual(len(files2), 2)  # 去重
        _, warn = discover_chat_files([str(self.root / "notes.pdf")])
        self.assertTrue(any("notes.pdf" in w for w in warn))
        _, warn = discover_chat_files(["/nonexistent/path/x.txt"])
        self.assertTrue(warn)

    def test_discover_max_files(self):
        files, warnings = discover_chat_files([str(self.root)], max_files=1)
        self.assertEqual(len(files), 1)
        self.assertTrue(any("上限" in w for w in warnings))

    def test_run_batch_and_summary(self):
        out_dir = self.root / "out"
        result = run_batch(
            [str(self.root / "chat_a.txt"), str(self.root / "chat_b.txt")],
            config=load_config(), output_dir=out_dir,
            formats=("json", "markdown", "csv"),
        )
        s = result["summary"]
        self.assertEqual(s["files_total"], 2)
        self.assertEqual(s["files_ok"], 2)
        self.assertGreaterEqual(s["messages_total"], 8)
        self.assertGreaterEqual(s["total_privacy_hits"], 1)  # B 含手机号
        self.assertIn("risk_level_counts", s)
        self.assertTrue((out_dir / "batch_summary.json").is_file())
        self.assertTrue((out_dir / "batch_summary.md").is_file())
        self.assertEqual(len(result["outputs"]), 3)  # 2 文件 + _aggregate
        # 摘要不含聊天正文
        raw = (out_dir / "batch_summary.json").read_text(encoding="utf-8")
        self.assertNotIn("13812345678", raw)
        self.assertNotIn("今天终于把方案交了", raw)
        md = to_markdown(result)
        self.assertIn("不是专业评估", md)
        self.assertIn("chat_a.txt", md)

    def test_run_batch_handles_bad_input(self):
        bad = self.root / "broken.txt"
        bad.write_bytes(b"\xff\xfe\x00\x81")
        out_dir = self.root / "out_bad"
        result = run_batch([str(bad), str(self.root / "chat_a.txt")],
                           output_dir=out_dir, formats=("json",))
        self.assertEqual(result["summary"]["files_ok"], 1)
        self.assertEqual(result["summary"]["files_failed"], 1)
        self.assertEqual(result["records"][0]["status"], "error")

    def test_run_batch_rejects_unknown_format(self):
        with self.assertRaises(ValueError):
            run_batch([str(self.root / "chat_a.txt")], formats=("exe",))

    def test_summarize_empty(self):
        out = summarize([])
        self.assertEqual(out["summary"]["files_total"], 0)
        self.assertEqual(out["summary"]["messages_avg"], 0.0)

    def test_cli_and_mcp_surface(self):
        cli_src = (ROOT / "scripts" / "main.py").read_text(encoding="utf-8")
        mcp_src = (ROOT / "mcp_server.py").read_text(encoding="utf-8")
        self.assertIn("add_parser('analyze-batch'", cli_src)
        self.assertIn("async def analyze_batch(", mcp_src)
        self.assertIn("from scripts.batch_analyzer import cmd_batch", cli_src)
        self.assertIn("from scripts.batch_analyzer import run_batch", mcp_src)

    def test_cmd_batch_cli(self):
        import argparse
        from scripts.batch_analyzer import cmd_batch
        args = argparse.Namespace(
            input=[str(self.root / "chat_a.txt")], glob=None,
            pattern="*.txt", format=["json"], output_dir=str(self.root / "cli_out"),
            max_files=None, platform="auto",
        )
        self.assertEqual(cmd_batch(args, load_config()), 0)
        self.assertTrue((self.root / "cli_out" / "batch_summary.md").is_file())


class TestPackagingHardening(unittest.TestCase):

    def test_verify_zip_rejects_forbidden_and_missing(self):
        import package
        with tempfile.TemporaryDirectory() as td:
            zp = Path(td) / "bad.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("SKILL.md", "x")
                zf.writestr("LICENSE", "x")
                zf.writestr("core/__pycache__/x.pyc", b"\x00")
                zf.writestr("core/a/b/c.py", "x")
            ok, errors, count = package.verify_zip(zp)
            self.assertFalse(ok)
            self.assertTrue(any("层级超限" in e for e in errors))
            self.assertTrue(any("禁止文件" in e for e in errors))
            self.assertTrue(any("缺少必需资源" in e for e in errors))

    def test_required_files_present_in_source(self):
        import package
        missing = [f for f in package.REQUIRED_FILES if not (ROOT / f).is_file()]
        self.assertEqual(missing, [])
        self.assertEqual(package.find_depth_violations(), [])

    def test_license_excluded_from_manifest(self):
        import package
        files, _, _ = package.collect_files(False, False)
        names = [str(rel) for _, rel in files]
        self.assertNotIn("LICENSE", names)
        self.assertFalse(any(n.lower().startswith("license") for n in names))
        self.assertNotIn("LICENSE", package.REQUIRED_FILES)

    def test_run_tests_pytest_detection(self):
        import run_tests
        def plain(): pass
        def with_fixture(client): pass
        with_fixture.pytestmark = []
        self.assertFalse(run_tests._is_pytest_function(plain))
        self.assertTrue(run_tests._is_pytest_function(with_fixture))


if __name__ == "__main__":
    unittest.main()
