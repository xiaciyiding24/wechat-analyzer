# config.json 配置参考

配置文件位于技能根目录。版本号与 `core/version.py` 保持单一来源；改版本请先改 `core/version.py`。

## 路径类

| 字段 | 默认 | 说明 |
|---|---|---|
| `data_dir` | `data` | 语义占位；相对路径会被归一，不会写回技能包 |
| `reports_dir` | `data/reports` | 同上 |
| `db_path` | `data/sessions/chat_history.db` | 仅绝对路径被采纳，否则回退运行时目录 |

**运行时数据目录**：默认 `<系统临时目录>/wechat-analyzer/`，可用环境变量 `WECHAT_ANALYZER_DATA_DIR` 覆盖。数据库、向量库、模型缓存、报告、截图、快照、画像都落在这里。配置里的相对路径不会拼回技能包。

## 分析开关（`analysis`）

| 字段 | 默认 | 影响 |
|---|---|---|
| `mbti_enabled` | `true` | MBTI 章节 |
| `bigfive_enabled` | `true` | 大五人格章节 |
| `sentiment_enabled` | `true` | 情感章节 |
| `prediction_enabled` | `true` | 预测相关 |
| `risk_detection_enabled` | `true` | 风险章节 |
| `relationship_enabled` | `true` | 关系健康度 |
| `group_enabled` | `true` | 群聊多主体 |
| `privacy_scan_enabled` | `true` | 隐私扫描 |
| `topic_enabled` | `true` | 话题地图 |

`inference_enabled` / `interpretation_enabled` 缺省按 `true` 处理（未显式写出时走代码默认值）。

## 话题地图（`topic`）

| 字段 | 默认 | 说明 |
|---|---|---|
| `top_keywords` | `20` | 输出关键词数 |
| `max_clusters` | `6` | 语义主题桶上限 |
| `session_gap_hours` | `4` | 超过该间隔切会话段 |
| `min_segment_messages` | `3` | 分段最小消息数 |
| `min_messages` | `5` | 低于此值输出"样本不足" |

## 群聊（`group_chat`）

| 字段 | 默认 | 说明 |
|---|---|---|
| `enabled` | `true` | 总开关 |
| `min_members` | `3` | 少于此数标记 `is_group=false` |
| `active_ratio` | `0.1` | 活跃度分层阈值 |
| `top_mentions` | `10` | @提及网络输出条数 |

## 隐私（`privacy_scan` / `privacy`）

| 字段 | 默认 | 说明 |
|---|---|---|
| `privacy_scan.enabled` | `true` | 本地 PII 扫描 |
| `privacy_scan.warn_in_report` | `true` | 报告内提示 |
| `privacy_scan.mask_before_llm` | `true` | **发往大模型前脱敏，建议保持开启** |
| `privacy_scan.include_samples` | `false` | 是否输出命中样本 |
| `privacy.telemetry` | `false` | 遥测，保持关闭 |
| `privacy.external_api` | `false` | 外部 API，保持关闭 |

## 导入导出（`import_export`）

`supported_inputs` 列出 15 种输入形态；`supported_outputs` 为 `json`/`html`/`markdown`/`csv`；`default_output` 为 `html`；`max_line_length=0` 表示不截断。

## 会话记忆（`session_memory`）

| 字段 | 默认 | 说明 |
|---|---|---|
| `enabled` | `true` | 快照功能 |
| `max_snapshots` | `50` | 保留条数 |
| `history_aware_persistence` | `true` | 画像跨会话累积 |

快照只存标量指标，不落聊天正文与昵称。

## AI 洞察与 LLM（`ai_insight` / `llm`）

| 字段 | 默认 | 说明 |
|---|---|---|
| `ai_insight.enabled` | `true` | 引擎可用（不等于默认调用） |
| `ai_insight.attach_to_cli` | `false` | 只有显式 `--ai` 才走外部模型 |
| `llm.enabled` | `false` | 云端 LLM 默认关闭 |
| `llm.model` / `base_url` / `api_key` | 空 | 由环境变量注入，优先级 `DEEPSEEK_API_KEY` > `LLM_API_KEY` |
| `llm.timeout` | `30` | 秒 |

## RAG / MiroFish / 预测

| 字段 | 默认 | 说明 |
|---|---|---|
| `rag.enabled` | `true` | 本地检索增强；首次需下载 embedding 模型 |
| `rag.model_name` | `BAAI/bge-small-zh-v1.5` | 向量模型 |
| `rag.persist_dir` | `data/vector_store` | 相对路径归一到运行时目录 |
| `rag.top_k` | `5` | 检索条数 |
| `mirofish.enabled` | `false` | 多智能体，默认关闭 |
| `conversation_predictor.enabled` | `true` | 四层融合预测 |
| `conversation_predictor.max_strategies` | `5` | 候选策略数 |
| `history_aware.min_history` | `10` | 画像训练最小样本 |

## 桌面捕获 / 语音 / Web

| 字段 | 默认 | 说明 |
|---|---|---|
| `desktop_capture.enabled` | `true` | 仅 Windows 生效 |
| `desktop_capture.clipboard_monitor.poll_interval` | `0.5` | 秒 |
| `desktop_capture.wechat_window.max_messages` | `200` | 读取上限 |
| `voice.enabled` | `true` | 无麦克风自动降级文本 |
| `voice.tts` / `voice.stt` | `auto` | 三级降级策略 |
| `web_server.host` | `127.0.0.1` | **不要绑定公网网卡** |
| `server.default_port` | `5000` | Web 服务端口 |

## 批量分析（v6.1.0）

| 字段 | 默认 | 说明 |
|---|---|---|
| `analysis.batch_enabled` | `true` | 批量分析总开关 |
| `batch.max_files` | `50` | 单次批量处理文件上限（MCP 默认 20） |
| `batch.default_formats` | `["json"]` | 逐文件报告默认格式，可选 json/markdown/csv/html |
| `batch.pattern` | `"*.txt"` | 目录扫描通配符 |

## 调优建议

- 隐私优先场景：保持 `llm.enabled=false`、`mirofish.enabled=false`、`privacy_scan.mask_before_llm=true`。
- 大批量分析：先设 `rag.enabled=false` 跑通流程，再单独开 RAG。
- 群聊误判：调高 `group_chat.min_members`；样本不足时不要强行解读主导度。
