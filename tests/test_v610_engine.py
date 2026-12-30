"""v6.1.0 统一配置 / 执行引擎 / 插件注册回归测试。"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.analyzer_base import AnalyzerBase, AnalyzerRegistry, register_analyzer
from core.config import (config_version, get_path, is_enabled, load_config,
                         safe_config)
from core.engine import (AnalysisBundle, analyze_messages, analyze_text,
                         describe_capabilities, parse_chat_text,
                         validate_chat_text)
from core.result import AnalysisResult
from core.version import __version__


# mbti / bigfive 要求 >= 10 条「对方」消息才通过 validate()，样本要足够长
SAMPLE = "\n".join([
    "我: 今天项目上线了，累但挺开心",
    "对方: 辛苦啦，晚上一起去吃顿好的庆祝一下吧",
    "我: 好啊，上次那家面馆怎么样",
    "对方: 不错，我周六订个位子，顺便把下周计划也聊聊",
    "对方: 我觉得做事前先把目标写清楚，后面的协作会顺畅很多",
    "我: 嗯，这次需求改了好几轮",
    "对方: 变化其实也正常，把每一步都记录下来，复盘时就不容易漏",
    "对方: 上次你提的方案我认真想了想，确实比原来的更稳妥",
    "我: 那就好，我还担心你觉得太保守",
    "对方: 不会，我更喜欢把风险先摆出来再讨论，这样大家心里都有底",
    "对方: 周末如果有空，我们一起去爬山放松一下，顺便聊聊下半年安排",
    "我: 可以啊，我看看时间安排",
    "对方: 你决定就行，我觉得先想清楚目标比埋头赶进度有效多了",
    "对方: 这周加班多吗，别太累着自己，身体最重要",
    "对方: 需要我帮忙整理复盘文档的话随时说一声",
    "对方: 我觉得把关键节点写进日历，后续跟进会轻松很多",
    "对方: 下周的评审我也会提前把材料发给你过目",
])


class TestUnifiedConfig(unittest.TestCase):

    def test_load_config_merges_defaults_and_version(self):
        cfg = load_config()
        self.assertEqual(cfg["version"], __version__)
        self.assertEqual(config_version(cfg), __version__)
        self.assertTrue(is_enabled(cfg, "privacy_scan.mask_before_llm"))
        self.assertFalse(is_enabled(cfg, "llm.enabled"))

    def test_get_path_and_is_enabled(self):
        cfg = {"a": {"b": "true", "c": 0}}
        self.assertEqual(get_path(cfg, "a.b"), "true")
        self.assertTrue(is_enabled(cfg, "a.b"))
        self.assertFalse(is_enabled(cfg, "a.c"))
        self.assertEqual(get_path(cfg, "a.missing", "fallback"), "fallback")

    def test_safe_config_redacts_secrets(self):
        cfg = {"llm": {"api_key": "sk-secret", "model": "deepseek-chat"},
               "nested": {"ZEP_API_KEY": "tok-123"}}
        safe = safe_config(cfg)
        self.assertEqual(safe["llm"]["api_key"], "***")
        self.assertEqual(safe["nested"]["ZEP_API_KEY"], "***")
        self.assertEqual(safe["llm"]["model"], "deepseek-chat")
        self.assertEqual(cfg["llm"]["api_key"], "sk-secret")  # 原对象未被修改

    def test_utils_load_config_delegates(self):
        from core.utils import load_config as utils_load_config
        self.assertEqual(utils_load_config()["version"], __version__)

    def test_load_config_invalid_json_raises(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "config.json"
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(bad)


class TestUnifiedEngine(unittest.TestCase):

    def test_validate_chat_text(self):
        ok, msg = validate_chat_text("")
        self.assertFalse(ok)
        self.assertIn("为空", msg)
        ok, _ = validate_chat_text(SAMPLE)
        self.assertTrue(ok)

    def test_parse_chat_text(self):
        messages, meta = parse_chat_text(SAMPLE)
        self.assertGreaterEqual(len(messages), 4)
        self.assertIn(meta["parser"], ("multi_source", "simple_lines"))
        self.assertTrue(meta["detected_platform"])

    def test_analyze_text_returns_bundle(self):
        bundle = analyze_text(SAMPLE)
        self.assertIsInstance(bundle, AnalysisBundle)
        self.assertEqual(bundle.version, __version__)
        self.assertGreaterEqual(len(bundle.messages), 4)
        self.assertIn("mbti", bundle.results)
        self.assertIn("sentiment", bundle.results)
        self.assertEqual(bundle.meta["total_messages"], len(bundle.messages))
        plain = bundle.to_dict()
        json.dumps(plain, ensure_ascii=False)  # 必须可序列化
        self.assertIn("results", plain)
        self.assertNotIn("content", plain["meta"])

    def test_analyze_messages_empty_is_safe(self):
        bundle = analyze_messages([])
        self.assertEqual(bundle.results, {})
        self.assertEqual(bundle.meta["total_messages"], 0)

    def test_progress_callback_and_analyzer_kwargs(self):
        events = []
        seen = {}

        class SpyAnalyzer(AnalyzerBase):
            name = "spy"
            description = "测试探针"

            def validate(self, messages):
                return True

            def analyze(self, messages, **kwargs):
                seen.update(kwargs)
                return AnalysisResult(analyzer_name=self.name, score=1.0, confidence=1.0)

        reg = AnalyzerRegistry()
        reg.register(SpyAnalyzer({"k": "v"}))
        bundle = analyze_messages(
            parse_chat_text(SAMPLE)[0], config={}, registry=reg,
            progress_callback=lambda *a: events.append(a[0]),
            analyzer_kwargs={"spy": {"top_keywords": 7}},
        )
        self.assertEqual(seen, {"top_keywords": 7})
        self.assertIn("done", events)

    def test_describe_capabilities(self):
        caps = describe_capabilities()
        self.assertEqual(caps["version"], __version__)
        self.assertGreaterEqual(caps["analyzer_count"], 12)
        self.assertFalse(caps["llm_enabled"])
        self.assertTrue(caps["privacy"]["mask_before_llm"])
        self.assertTrue(any(a["name"] == "topic" for a in caps["analyzers"]))


class TestRegistryPluginAPI(unittest.TestCase):

    def tearDown(self):
        AnalyzerRegistry._plugins.pop("unit_test_plugin", None)
        AnalyzerRegistry._plugins.pop("unit_test_disabled", None)

    def test_decorator_and_discovery(self):
        @register_analyzer("unit_test_plugin")
        class PluginAnalyzer(AnalyzerBase):
            name = "unit_test_plugin"
            description = "自定义插件"

            def validate(self, messages):
                return True

            def analyze(self, messages, **kwargs):
                return AnalysisResult(analyzer_name=self.name, score=42.0, confidence=90.0)

        from analyzers import create_default_registry
        reg = create_default_registry({"analysis": {"unit_test_plugin_enabled": True}})
        self.assertIn("unit_test_plugin", reg.list())
        result = reg.run_one("unit_test_plugin", [])
        self.assertEqual(result.score, 42.0)
        desc = [d for d in reg.describe() if d["name"] == "unit_test_plugin"]
        self.assertEqual(desc[0]["description"], "自定义插件")
        self.assertEqual(desc[0]["class"], "PluginAnalyzer")

        disabled = create_default_registry({"analysis": {"unit_test_plugin_enabled": False}})
        self.assertNotIn("unit_test_plugin", disabled.list())

    def test_decorator_rejects_non_analyzer(self):
        with self.assertRaises(TypeError):
            @register_analyzer("bad")
            class NotAnAnalyzer:
                pass


if __name__ == "__main__":
    unittest.main()
