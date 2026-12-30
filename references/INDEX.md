# references/ 索引

本目录存放 `SKILL.md` 通过 `@references/...` 引用的补充文档。按需读取，不要一次性全部加载。

| 文档 | 用途 | 何时读 |
|---|---|---|
| [cli-reference.md](cli-reference.md) | CLI 16 个子命令的完整参数、输入输出与退出码 | 需要用命令行执行分析/预测/导出时 |
| [mcp-tools.md](mcp-tools.md) | MCP Server 32 个工具的参数签名与返回约定 | 通过 MCP 客户端调用时 |
| [input-formats.md](input-formats.md) | 各平台粘贴格式、解析规则与常见陷阱 | 用户粘贴内容解析不出来时 |
| [config-reference.md](config-reference.md) | `config.json` 逐字段说明与调优建议 | 需要调整分析开关、隐私或预测参数时 |
| [error-handling.md](error-handling.md) | 错误映射、降级矩阵与边界案例 | 命令报错或结果异常时 |
| [scope-and-privacy.md](scope-and-privacy.md) | 能力边界、免责声明与数据落点 | 首次使用、交付结论、隐私敏感场景 |

## 概念速览

| 术语 | 通俗解释 | 缺失后果 |
|---|---|---|
| 统一引擎 | `core/config.py` + `core/engine.py`，CLI/MCP/批量共用同一条配置、解析、分析链路 | 双入口各自实现时口径会漂移 |
| 插件分析器 | 用 `@register_analyzer` 声明自定义分析器，无需改动内置注册表 | 扩展需侵入式修改 `analyzers/__init__.py` |
| 批量分析 | 一次处理多份聊天导出，输出逐文件报告 + 只含指标的跨文件对比 | 需逐份手工运行并自行汇总 |
| jieba | 中文分词器，把"我今天很开心"切成"我/今天/很/开心" | 核心功能仍可用，人格/情感准确率下降；话题地图降级为内置词表最长匹配并降低置信度 |
| RAG | 本地记忆库，基于历史对话做检索增强预测 | 预测回退到规则层，分析功能不受影响；首次使用需联网下载 embedding 模型 |
| MiroFish | 多智能体模拟，生成多个候选回复并投票 | 默认关闭，不影响核心分析 |
| 本地图谱 | SQLite 实现的实体关系库，替代云端图服务 | 默认本地，无需联网 |
| 跨会话快照 | 只保存指标数值的历史记录，不保存聊天原文 | 关闭后无法做趋势对比 |

## 阅读顺序建议

1. 新手：`RUNBOOK.md` → `FAQ.md` → 本目录的 `scope-and-privacy.md`
2. 用 CLI：`cli-reference.md` → `input-formats.md` → `error-handling.md`
3. 用 MCP：`mcp-tools.md` → `config-reference.md`
4. 排障：`doctor` 命令 → `error-handling.md` → `FAQ.md`

## 文档维护约定

- 数字口径（分析器数、CLI 子命令数、MCP 工具数）必须与代码一致；`tests/test_v500_doc_facts.py` 会自动对账。
- 新增命令或工具时，先改代码，再改 `SKILL.md` 与本目录对应文档。
- 不要在 `references/` 中放运行时数据或用户聊天样本。

> 更多背景见 [README.md](../README.md)、[CHANGELOG.md](../CHANGELOG.md)。
