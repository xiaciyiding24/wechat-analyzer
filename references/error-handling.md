# 错误处理与降级矩阵

## 错误呈现

- CLI 主入口全局接入 `friendly_errors.py`：异常默认转成中文"标题 / 原因 / 解决"提示，写到标准错误，退出码 `1`。
- 全局参数 `--debug` 输出完整堆栈，用于定位未知错误；不要在日常使用中默认开启。
- Ctrl+C 退出码 `130`，属正常取消。
- MCP 工具返回合法 JSON 错误信封；超限输出先压缩序列化，仍超限返回错误信封，绝不返回半截 JSON。

## 排障顺序

1. `python scripts/main.py doctor` — 依赖、配置、目录、编码逐项自检。
2. 检查输入来源是否唯一、文件是否存在、编码是否为 UTF-8/GB18030。
3. MCP 场景先调 `get_skill_status` 看版本、工具数与 SDK 代际。
4. 加 `--debug` 看堆栈。
5. 仍无法解决时查 `FAQ.md` 或 `RUNBOOK.md`。

## 依赖缺失降级

| 缺失项 | 影响 | 处理 |
|---|---|---|
| `jieba` | 人格/情感准确率下降；话题地图按内置词表最长匹配并降置信度 | `pip install -r requirements.txt` |
| `sentence-transformers` / `chromadb` | RAG 预测不可用，回退规则层 | `pip install -r requirements-rag.txt` |
| `mcp` | MCP Server 无法 `run()`；模块仍可导入自检 | `pip install mcp` |
| `flask` / `jinja2` / `python-docx` / `python-pptx` | 仅影响 Web 与 v1 报告/导入 | 核心 CLI 不受影响，或 `analyze-v2 --html` 替代 |
| `python-dotenv` | `scripts/mirofish_config.py` 顶层依赖，未列入 requirements | 属遗留死代码，无入口引用，勿直接导入 |

## 常见错误映射

| 报错 | 原因 | 建议 |
|---|---|---|
| `ModuleNotFoundError: No module named 'jieba'` | 未装分词依赖 | `pip install jieba` |
| `FileNotFoundError` | 路径错误或工作目录不对 | 确认路径，必要时改绝对路径 |
| `PermissionError: denied` | 文件被微信/Word 占用或无写权限 | 关闭占用程序，换输出路径 |
| `UnicodeDecodeError` | 编码特殊或文件损坏 | 编辑器另存为 UTF-8 后重试 |
| `JSONDecodeError` | 本地缓存/快照 JSONL 损坏 | 删除损坏行或缓存后重跑；程序会自动跳过坏行 |
| `ConnectionError` / 超时 | 仅 RAG 首次下载模型或启用 LLM 时才需要网络 | 检查代理；不需要联网功能时关闭相关开关 |
| `MemoryError` | 单次消息量过大 | 分段处理，建议每段 ≤ 500 条 |
| LLM 调用失败 / 无 Key | 未配置 API Key 或网络不通 | 自动降级本地模板；**告知用户结论非模型生成** |

## 边界情况与预期行为

| 边界 | 预期行为 |
|---|---|
| 空输入 / 0 条消息 | 拒绝分析，给出补充内容的提示 |
| 只有 1 条消息 | 基础分析可跑；人格类结论标注"样本不足，仅供参考" |
| 话题地图 < 5 条 | 输出"样本不足"，其余章节照常 |
| 群聊 < 3 人 | 标记 `is_group=false` 并说明原因，不伪造指标 |
| 无 jieba | 降级词表匹配并明示漏词风险，不产出假精确词云 |
| 非 Windows 执行 `capture` | 说明平台限制，建议改用 `--paste` |
| 微信窗口未运行 | 报告原因，不返回空分析结果 |
| 快照文件损坏 | 跳过损坏行与缺 `id` 行，不影响新快照 |
| JSON 输出超限 | 返回合法错误信封，建议改用文件导出 |
| 输出目录不存在 | 自动创建父目录；路径含空格需加引号 |
| 同时给多个输入源 | 先询问用户，不要静默选择 |

## 不要做的事

- 不要吞掉 `KeyboardInterrupt` 后继续运行。
- 不要在缺依赖时伪装成"分析成功"，必须说明降级。
- 不要向技能包内写 `.db` / `.pyc` / 报告等运行产物。
- 不要在没有免责声明的情况下交付人格、情感、关系类结论。
- 不要臆造不存在的 CLI 参数或 MCP 工具名。
