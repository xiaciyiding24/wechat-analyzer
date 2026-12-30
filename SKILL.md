---
name: wechat-analyzer
display_name: 微信聊天分析助手
display_name_en: WeChat Analyzer
description: 完全本地分析微信/QQ/iMessage/短信/邮件等聊天记录，生成话题地图、MBTI 与大五人格、情感趋势、关系健康度、群聊结构、隐私泄露与风险预警，支持四层融合回复预测、批量分析与跨文件对比、跨会话趋势对比、桌面微信捕获与 Markdown/CSV/HTML/JSON 导出。触发词：微信聊天分析、聊天记录分析、话题地图、MBTI分析、情感分析、隐私扫描、群聊分析、对话预测、批量分析聊天记录、导出聊天报告、捕获微信消息、帮我脱敏、聊天趋势、他是什么意思、下一步该怎么聊。
description_zh: 隐私优先的本地聊天分析：话题地图、人格与情感洞察、隐私扫描、群聊与回复预测，零数据外传。
description_en: Privacy-first local chat analysis with topic maps, personality and emotion insights, PII scanning, group analysis and reply prediction. No data leaves your machine.
examples_zh:
- "分析这段微信聊天记录，看看我们反复在聊什么、谁更爱聊"
- "他最近回复变冷淡了，帮我看情感趋势和关系健康度"
- "根据这段对话，预测他下一句大概会怎么回"
- "批量分析这个文件夹里的多份聊天导出，对比关系健康度和隐私命中"
examples_en:
- "Analyze this WeChat conversation and show the recurring topics and who talks about what"
- "Check the emotional trend and relationship health of this chat"
- "Predict what they are most likely to reply next"
version: 6.1.0
author: user
allowed-tools: Bash, Read, Glob, Grep
tags:
- wechat
- chat-analysis
- privacy-first
- topic-modeling
- mbti
- big-five
- sentiment
- relationship-health
- group-chat
- pii-detection
- conversation-prediction
- mcp-server
- local-llm
- rag
- desktop-capture
triggers:
- "分析微信聊天记录"
- "聊天记录分析"
- "话题地图"
- "这段聊天在聊什么"
- "聊天高频词"
- "谁更爱聊什么"
- "MBTI分析"
- "大五人格"
- "性格分析"
- "情感分析"
- "他是什么意思"
- "TA 是怎么想的"
- "分析我们关系"
- "关系健康度"
- "这段对话有什么问题"
- "风险检测"
- "聊天记录有没有暴露隐私"
- "帮我脱敏"
- "群聊分析"
- "群里谁话最多"
- "聊天趋势"
- "对比上次分析"
- "导出聊天记录表格"
- "生成CSV"
- "导出Markdown"
- "生成聊天报告"
- "对话预测"
- "下一步该怎么聊"
- "回复建议"
- "个性化预测"
- "捕获微信消息"
- "读取微信窗口"
- "桌面微信捕获"
- "剪贴板监控"
- "多源聊天导入"
- "AI深度解读"
- "推演对话走向"
- "提取聊天意图"
- "语音分析"
- "环境自检"
- "MCP分析"
- "批量分析"
- "多份聊天记录对比"
---

# 微信聊天分析助手 v6.1.0

**本地、隐私优先的聊天分析技能。** 全部计算在本机完成；默认不发起任何外部网络请求。

> ## ⚠️ 硬约束：分析结果仅供参考，**不是专业评估**
>
> MBTI / 大五 / 情感 / 风险 / 关系健康度 / 群聊 / 推演 / 回复预测均为**启发式估计**，准确率有限。
> 隐私扫描是**正则识别**，只覆盖格式明确的个人信息，**不保证查全**。
> 不得用于专业心理评估、临床诊断、职业选择、感情决策或法律判断。
> 每次向用户交付结论时，必须附带此免责声明的简要版本。

## 1. 能力边界（当前口径）

| 项目 | 当前事实 |
|---|---|
| 分析器 | `12 个分析器`：mbti / bigfive / sentiment / risk / scenario / pattern / inference / interpretation / relationship / group / privacy / topic；支持 `@register_analyzer` 插件扩展 |
| CLI | `16 个子命令`，入口 `scripts/main.py` |
| MCP | `MCP Server 32 工具`（stdio，兼容 mcp 1.x 与 2.x），入口 `mcp_server.py` |
| 引擎 | `core/config.py` 统一配置 + `core/engine.py` 统一解析/执行链路，CLI 与 MCP 同口径 |
| 批量 | `analyze-batch` / MCP `analyze_batch`：多文件逐份报告 + 跨文件指标对比（不落聊天正文） |
| 预测 | Rule + RAG + MiroFish + HistoryAware 四层融合，动态权重 |
| 导出 | JSON / HTML（单文件离线）/ Markdown / CSV |
| 隐私 | 100% 本地计算；运行时数据落系统临时目录；发往 LLM 前自动脱敏 |

能力说明与算法细节见 `@references/INDEX.md`。

## 2. 何时使用 / 场景路由

根据用户意图选择**唯一**主路径；不确定时先问一句"要分析、预测还是导出？"。

| 用户意图 | 首选动作 | 备选 |
|---|---|---|
| 想知道聊了什么 / 高频词 / 谁爱聊什么 | `analyze-v2`（话题地图章节） | MCP `get_topic_analysis` |
| 人格 / 性格 / 情感 / 关系 / 风险 | `analyze-v2` | MCP `analyze_chat` 或单项工具 |
| 群聊结构、谁主导、@关系网 | `analyze-v2`（≥3 人自动启用） | MCP `get_group_analysis` |
| 隐私泄露、脱敏 | `analyze-v2`（隐私章节） | MCP `scan_privacy` |
| 预测下一句 / 下一步怎么聊 | `predict-v2` | MCP `predict_reply` |
| 训练个性化回复画像 | MCP `train_reply_predictor` | — |
| 对比两次分析 / 趋势 | `session --compare` | MCP `compare_analysis_sessions` |
| 导出报告 | `analyze-v2` 加导出参数 | MCP `export_chat_report` |
| 一次分析多份聊天导出 / 跨文件对比 | `analyze-batch` | MCP `analyze_batch` |
| 不想复制粘贴，直接读微信桌面端 | `capture`（仅 Windows） | MCP `capture_clipboard` / `capture_wechat_window` |
| 环境报错 / 首次安装 | `doctor` | MCP `get_skill_status` |
| 日历事件 / 定时任务 / Web 界面 | `calendar` / `schedule` / `serve`（v1 兼容命令） | — |

## 3. 执行流程

当用户需要做 XX 时，严格按以下步骤执行，不要跳步：

1. **确认意图与范围** — 判定属于"分析 / 预测 / 导出 / 捕获 / 状态"中的哪一类；确认用户已授权使用这段聊天记录。
2. **取得输入** — 用户粘贴文本、给出文件路径，或明确要求桌面捕获。输入优先级：`--paste` > `--input` > `--file` > `capture`；**只能选其一**，同时给出多个时先询问。
3. **预检与校验** — 按第 4 节规则检查文件存在性、编码、消息数量、平台格式与输出路径；必要时先跑 `doctor`。预检失败时**不要继续分析**，先给出可执行的修复建议。
4. **执行** — 在第 6 节给出的命令中选择；命令必须写全参数，不要臆造不存在的开关。MCP 客户端优先直接调用工具；CLI 场景用 Bash 执行。
5. **验证输出** — 确认报告文件已生成且非空；JSON 导出必须能被 `json.loads` 解析；若输出为空或异常，按第 8 节降级重试一次。
6. **交付并声明约束** — 汇总关键结论（不超过 5 条），说明数据落点，并附免责声明。涉及隐私命中时提醒"正则识别不保证查全"，涉及人格/情感结论时提醒"启发式估计"。

## 4. 输入校验规则

### 4.1 来源与格式

| 来源 | 要求 | 校验动作 |
|---|---|---|
| `--paste` | 粘贴内容以单独一行 `END` 结束 | 空内容直接拒绝；提示重新粘贴 |
| `--input` | 本地文本/HTML/CSV/JSON 文件路径 | 文件必须存在且可读；自动识别 utf-8-sig → utf-8 → gb18030 |
| `--file` | v1 兼容导入（docx/pdf/json 等） | 依赖缺失时提示改用 txt 导出 |
| `capture` | 仅 Windows + 微信桌面端运行 | 非 Windows 或未发现窗口时说明原因并降级到 `--paste` |

支持的平台标识符：`auto`、`wechat`、`qq`、`imessage`、`simple`、`wechat_html`、`csv`、`tsv`、`json`、`jsonl`。自动识别不准时用 `--platform` 手工指定；不要猜测平台，优先交给 `auto`。

### 4.2 边界阈值

| 场景 | 阈值 | 处理方式 |
|---|---|---|
| 空输入 / 0 条消息 | 硬性失败 | 停止分析，提示补充内容 |
| 话题地图 | 少于 5 条消息 | 该章节输出"样本不足"，其余章节照常 |
| 群聊分析 | 少于 3 个发送者 | 标记 `is_group=false`，输出说明而非伪造指标 |
| 单次分析 | 建议 ≤ 500 条 | 超出时提示耗时增加，建议分段处理 |
| 无 jieba | 依赖缺失 | 话题地图降级为内置词表最长匹配并**降低置信度**，正文明确标注漏词风险 |
| 无 RAG 依赖 | `sentence-transformers` / `chromadb` 缺失 | 预测回退到规则层，分析功能不受影响 |
| 长 JSON 输出 | 超出消息上限 | 先压缩序列化，仍超限返回合法错误信封，**不返回半截 JSON** |

### 4.3 输出路径

- 报告/数据库/向量库/快照/画像统一落在运行时数据目录：默认系统临时目录下的 `wechat-analyzer/`，可用环境变量 `WECHAT_ANALYZER_DATA_DIR` 覆盖。
- 配置中的**相对路径不会写回技能包**；只有绝对路径被采纳。不要向技能包内写任何运行产物。
- 用户指定的导出路径若其父目录不存在，先创建目录；路径含空格时必须加引号。

## 5. 标准命令

所有命令从技能根目录执行。完整参数与示例见 `@references/cli-reference.md`。

```bash
python scripts/main.py doctor                                  # 环境自检（排障第一步）
python scripts/main.py analyze-v2 --paste                      # 粘贴分析（全部章节）
python scripts/main.py analyze-v2 --input 聊天记录.txt          # 文件分析（自动识别编码）
python scripts/main.py analyze-v2 --input 聊天.txt --platform wechat --html report.html
python scripts/main.py analyze-v2 --paste --markdown report.md --csv metrics.csv --export result.json
python scripts/main.py analyze-v2 --paste --ai --label 和TA     # 追加 AI 洞察 + 快照备注
python scripts/main.py analyze-v2 --paste --no-snapshot        # 不写入历史快照
python scripts/main.py predict-v2 --paste --seed 0             # 可复现的四层融合预测
python scripts/main.py session --list                         # 快照列表
python scripts/main.py session --save --label 第一阶段
python scripts/main.py session --compare --id 20261015_1432
python scripts/main.py capture --source clipboard --seconds 30  # Windows 剪贴板捕获
python scripts/main.py capture --source window                 # Windows 微信窗口读取
python scripts/main.py report-v2 --format markdown             # 用最近结果重出报告
python scripts/main.py demo                                    # 内置示例一键体验
python scripts/main.py voice                                   # 语音/打字交互
python scripts/main.py analyze-batch ./exports --format markdown csv  # 批量分析 + 跨文件对比
```

全局开关 `--debug` 放在子命令前后均可，用于查看完整堆栈。

## 6. MCP 接口

以 stdio 方式启动：`python mcp_server.py`。客户端配置模板见 `@templates/mcp-config.json`。

32 个工具按用途分组：

- **聊天分析（13）**：`analyze_chat`、`get_mbti_analysis`、`get_bigfive_analysis`、`get_sentiment_analysis`、`get_risk_analysis`、`get_relationship_health`、`get_scenario`、`get_pattern_analysis`、`get_inference_analysis`、`get_interpretation_analysis`、`get_group_analysis`、`get_topic_analysis`、`scan_privacy`
- **AI 洞察（6）**：`ai_personality_insight`、`ai_emotion_narrative`、`ai_relationship_advice`、`ai_risk_interpretation`、`ai_prediction_explanation`、`ai_insight_from_chat`
- **预测与画像（3）**：`predict_reply`、`train_reply_predictor`、`get_prediction_profile`
- **导入导出与批量（3）**：`import_chat_from_text`、`export_chat_report`、`analyze_batch`
- **会话趋势（3）**：`save_analysis_session`、`list_analysis_sessions`、`compare_analysis_sessions`
- **桌面捕获（3）**：`capture_clipboard`、`capture_wechat_window`、`get_desktop_status`
- **系统（1）**：`get_skill_status`

使用约定：

1. `chat_text` 为空字符串时工具返回错误说明，不要传空串试探。
2. `get_skill_status` 报告真实版本、分析器名单、工具数与 `mcp_sdk_generation`；排障时优先调用它。
3. AI 洞察类工具在无 API Key 时降级为本地模板，须在交付时说明"非模型生成"。
4. 工具清单与参数签名见 `@references/mcp-tools.md`；不要臆造工具名。
5. 缺 MCP SDK 时服务端模块仍可导入（`get_skill_status` 可用于自检），但 `run()` 会提示 `pip install mcp`。

## 7. 配置与参数

配置文件为 `config.json`，逐字段说明见 `@references/config-reference.md`。常用开关：

| 路径 | 默认 | 作用 |
|---|---|---|
| `analysis.topic_enabled` | `true` | 话题地图章节 |
| `analysis.group_enabled` | `true` | 群聊多主体章节 |
| `analysis.privacy_scan_enabled` | `true` | 隐私泄露扫描 |
| `privacy_scan.mask_before_llm` | `true` | 发往大模型前先脱敏，**不要关闭** |
| `ai_insight.attach_to_cli` | `false` | 只有显式 `--ai` 才调用外部模型 |
| `llm.enabled` | `false` | 云端 LLM 默认关闭，隐私优先 |
| `rag.enabled` | `true` | 本地检索增强，首次需下载模型 |
| `mirofish.enabled` | `false` | 多智能体模拟，默认关闭 |
| `desktop_capture.enabled` | `true` | 桌面捕获（仅 Windows） |
| `voice.enabled` | `true` | 语音交互，无麦克风自动降级文本 |
| `session_memory.max_snapshots` | `50` | 快照保留条数 |
| `analysis.batch_enabled` | `true` | 批量分析开关 |
| `batch.max_files` | `50` | 单次批量处理文件上限 |

常用环境变量：`WECHAT_ANALYZER_DATA_DIR`（运行时数据目录）、`DEEPSEEK_API_KEY`（AI 洞察，优先级最高）、`LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL`（OpenAI 兼容端点）。

## 8. 错误处理与降级

CLI 出错时默认输出中文"原因 + 解决"提示，退出码 `1`；Ctrl+C 退出码 `130`。排障顺序：`doctor` → 检查输入 → 加 `--debug` 看堆栈。

| 现象 | 根因 | 处理 |
|---|---|---|
| 缺 `jieba` | 未装分词依赖 | `pip install -r requirements.txt`；分析照常但准确率下降 |
| 缺 `sentence_transformers` / `chromadb` | 未装 RAG 依赖 | 预测回退规则层；核心分析不受影响 |
| 缺 `mcp` | 未装 MCP SDK | `pip install mcp`；不影响 CLI |
| `FileNotFoundError` | 路径错误 | 确认路径与工作目录 |
| 编码报错 | 非 utf-8/gb18030 | 用编辑器另存为 UTF-8 后重试 |
| LLM 调用失败 / 无 Key | 未配置或网络不通 | 自动降级为本地模板；**告知用户结论非模型生成** |
| 非 Windows 执行 `capture` | 平台能力缺失 | 说明仅 Windows 支持，改用 `--paste` |
| 群聊只有 2 人 | 不满足最小成员数 | 输出说明，不编造主导度 |
| 话题词认不出 | 无 jieba 或专名未登录词表 | 提示 `pip install jieba`，并降低置信度解读 |
| JSON 超限 | 输出体积过大 | 工具返回合法错误信封；改用文件导出 |
| 快照读取异常 | JSONL 有损坏行 | 损坏行与缺 `id` 行自动丢弃，不影响新快照 |

完整错误映射见 `@references/error-handling.md`；FAQ 见 `FAQ.md`，新手速查见 `RUNBOOK.md`。

## 9. 参考资料与模板

按需要读取，不要一次性全部加载：

- `@references/INDEX.md` — 高级功能索引与概念解释
- `@references/cli-reference.md` — CLI 全部子命令、参数、输入输出契约
- `@references/mcp-tools.md` — 32 个 MCP 工具的参数与返回格式
- `@references/input-formats.md` — 各平台粘贴格式、解析规则与常见陷阱
- `@references/config-reference.md` — `config.json` 逐字段说明与调优建议
- `@references/error-handling.md` — 错误码、降级矩阵与边界案例
- `@references/scope-and-privacy.md` — 能力边界、免责声明与数据落点
- `@templates/report-outline.md` — 分析报告结构模板
- `@templates/mcp-config.json` — MCP 客户端接入配置模板

## 10. 上传与打包

**目录层级硬约束**：Skill 平台仅支持两级目录结构（根目录 / 一级子目录 / 文件）。
不要出现 `core/__pycache__/x.pyc` 这类三级路径，否则上传会报"目录层级超限"。
`package.py` 会在打包前自动检测并中止。

提交市场前执行：

```bash
python clean.py --check      # 退出码 1 表示有残留
python clean.py              # 清理 .pyc / .db / 缓存（含嵌套 __pycache__ 目录）
python package.py --list                       # 预览打包清单（含层级检查）
python package.py                              # 生成 dist/wechat-analyzer.zip
python package.py --verify dist/wechat-analyzer.zip  # 校验 zip 完整性与必需资源
```

包内不得含 `.pyc`、`.db`、`.env`、`LICENSE`（无扩展名文件，平台拒绝）、运行时聊天数据或二进制产物；全部词表/模板/测试均包含。
直接运行 `python -m unittest` 会在子目录生成 `__pycache__`；请改用 `python run_tests.py`，或先设置 `PYTHONDONTWRITEBYTECODE=1`。

## 11. 已知问题

- `scripts/mirofish_config.py` 的 `python-dotenv` 已改为可选依赖，`Config.UPLOAD_FOLDER` 已补齐并指向运行时数据目录；但 `scripts/mirofish_services_*.py` 仍属遗留死代码，当前 CLI/MCP 无入口引用，详见 `RUNBOOK.md` 与 `FAQ.md`。
- Web 仪表盘为 v1.2.0 的 Flask 版，仅监听 `127.0.0.1` 且无鉴权；不要绑定公网地址。

## 🆕 v6.1.0 统一引擎 + 批量分析 + 工程化加固

- **统一配置与执行引擎**：新增 `core/config.py`（安全默认值深合并、嵌套读取、密钥脱敏）与 `core/engine.py`（`AnalysisBundle` / `parse_chat_text` / `analyze_text` / `analyze_messages` / `describe_capabilities`）；CLI、MCP 与批量分析收敛到同一条解析/执行链路，消除双入口口径漂移。
- **插件式扩展**：`AnalyzerRegistry` 新增 `@register_analyzer` 装饰器、`register_plugin_analyzers()`、`describe()` 与逐分析器 `analyzer_kwargs` 透传，第三方分析器无需修改 `analyzers/__init__.py`。
- **批量分析与跨文件对比**：新增 CLI `analyze-batch` 与 MCP `analyze_batch`；支持多文件/目录批量导入，逐文件输出 JSON/Markdown/CSV/HTML 报告，聚合摘要只含指标数值与高频主题词（不含聊天正文与昵称），产物落在运行时数据目录 `batch/`。
- **质量与交付加固**：修复 `run_tests.py` 将 pytest fixture/parametrize 用例误包成 `FunctionTestCase` 导致的 25 个假错误；`scripts/mirofish_config.py` 移除硬依赖并补齐 `UPLOAD_FOLDER`；`package.py` 增加 zip 完整性与必需资源校验、`--verify` 模式并保留 `LICENSE`；`clean.py --check` 同时检查目录层级。

## 12. 版本历史

- **v6.1.0** 统一核心引擎 + 插件式分析器注册 + 批量分析与跨文件对比（CLI 15 → 16 子命令、MCP 31 → 32 工具）+ 测试运行器/遗留配置/打包校验加固
- **v6.0.0** 话题地图 + MCP SDK 兼容：新增 `topic_analyzer`（TF-IDF 关键词 / 语义主题 / 说话人关注点 / 分段切换 / 冷热变化 / 无 jieba 词表降级）+ 新增 `get_topic_analysis`（30 → 31 工具）+ 兼容 mcp 1.x/2.x + JSON 超限不再产生半截输出
- **v5.0.0** 隐私扫描 + 群聊多主体 + 跨会话趋势 + 多格式导出；粘贴解析与 self/other 口径治本；运行产物移出技能包；MCP 18 → 30 工具 / CLI 15 子命令
- **v4.0.0** 桌面微信捕获 + 历史感知个性化预测 + 马尔可夫链与回复时间模式
- **v3.0.0** AI 深度洞察 + 多源数据导入 + MCP Server
- **v2.9.0** 关系健康度五维 + 情感滚动趋势/转折点 + SAPI 零依赖语音会话
- **v2.8.0 及以前** 详见 `CHANGELOG.md` 与 `README.md`

> 完整功能说明见 `README.md` | 变更记录见 `CHANGELOG.md` | 故障排查见 `FAQ.md`
