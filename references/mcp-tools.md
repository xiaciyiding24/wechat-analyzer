# MCP 工具参考（32 个工具）

启动：`python mcp_server.py`（stdio）。兼容 mcp 1.x `FastMCP` 与 2.x `MCPServer`，实际代际由 `get_skill_status` 的 `mcp_sdk_generation` 上报。

客户端配置模板见 [`templates/mcp-config.json`](../templates/mcp-config.json)。

## 通用约定

- `chat_text` 为空字符串时返回错误说明；不要传空串试探。
- 所有工具返回 JSON 字符串（分析类为结构化结果，错误为合法错误信封）。
- 输出超限时先尝试紧凑序列化，仍超限返回合法错误信封，不会产生半截 JSON。
- AI 洞察类工具在无 Key 时降级为本地模板交付；必须在结论中说明"非模型生成"。
- 工具数由 `get_skill_status` 实时反查，不在代码里硬编码。

## 1. 聊天分析类（13）

| 工具 | 参数 | 返回要点 |
|---|---|---|
| `analyze_chat` | `chat_text=''`, `export_format='summary'`, `platform='auto'` | 全维度合并结果 |
| `get_mbti_analysis` | `chat_text=''` | MBTI 类型、置信度、稳定性 |
| `get_bigfive_analysis` | `chat_text=''` | OCEAN 五维分数 |
| `get_sentiment_analysis` | `chat_text=''` | 情感分布、滚动趋势、转折点 |
| `get_risk_analysis` | `chat_text=''` | 风险类型、等级、证据、建议 |
| `get_relationship_health` | `chat_text=''` | 五维健康分与等级 |
| `get_scenario` | `chat_text=''` | 恋爱/工作/社交/重要场景分布 |
| `get_pattern_analysis` | `chat_text=''` | 主动率、回复速度、活跃时段 |
| `get_inference_analysis` | `chat_text=''` | 7 大推演，含马尔可夫链与回复时间模式 |
| `get_interpretation_analysis` | `chat_text=''` | 意图/实体/话题/立场解读 |
| `get_group_analysis` | `chat_text=''` | 成员占比、活跃分层、点名网、双人平衡 |
| `get_topic_analysis` | `chat_text=''` | TF-IDF 关键词、语义主题、人物关注点、冷热、切换 |
| `scan_privacy` | `chat_text=''`, `return_masked=False` | 10 类 PII 命中；`return_masked=True` 返回脱敏文本 |

## 2. AI 洞察类（6）

| 工具 | 主要参数 | 说明 |
|---|---|---|
| `ai_personality_insight` | `mbti_type`, `mbti_confidence`, `dimension_scores`, `openness`, `conscientiousness`, `extraversion`, `agreeableness`, `neuroticism`, `key_messages` | 需先跑基础分析再回填参数 |
| `ai_emotion_narrative` | `overall_tone`, `positive_pct`, `negative_pct`, `self_positive`, `self_negative`, `turning_points`, `timeline_summary` | 情感叙事 |
| `ai_relationship_advice` | 五维分数 + 五维描述 + `overall_rating`, `relationship_type`, `key_messages` | 关系建议 |
| `ai_risk_interpretation` | `risk_type`, `risk_level`, `confidence`, `evidence`, `context` | 风险解读 |
| `ai_prediction_explanation` | `other_personality`, `predicted_reply`, `confidence`, `alternative_styles`, `recent_context` | 预测解释 |
| `ai_insight_from_chat` | `chat_text=''`, `insight_type='all'`, `platform='auto'` | **推荐**：解析→分析→构造上下文→洞察一条龙 |

`insight_type` 可选 `personality_insight` / `emotion_narrative` / `relationship_advice` / `risk_interpretation` / `prediction_explanation` / `all`。

## 3. 预测与画像类（3）

| 工具 | 参数 | 说明 |
|---|---|---|
| `predict_reply` | `chat_text=''`, `mbti_self=''`, `mbti_other=''`, `scenario=''` | 四层融合 + 历史画像 |
| `train_reply_predictor` | `chat_text=''` | 从真实聊天训练并落盘个性化画像 |
| `get_prediction_profile` | 无 | 查看画像积累程度与样本数 |

## 4. 导入导出与批量类（3）

| 工具 | 参数 | 说明 |
|---|---|---|
| `import_chat_from_text` | `chat_text=''`, `source_format='auto'` | 微信/QQ/iMessage/CSV/JSON 等格式识别 |
| `export_chat_report` | `chat_text=''`, `export_format='markdown'`, `output_path=''`, `platform='auto'` | 支持 markdown/csv/html/json；`output_path` 为空时返回内容而非写文件 |
| `analyze_batch` | `paths=''`, `directory=''`, `pattern='*.txt'`, `formats='json'`, `max_files=20` | 批量分析多文件/目录，返回跨文件指标摘要与输出路径（不含聊天正文） |

`paths` 支持逗号或换行分隔的多个路径；`formats` 支持 `json/markdown/csv/html` 逗号分隔；产物落在 `WECHAT_ANALYZER_DATA_DIR/batch`。

## 5. 会话趋势类（3）

| 工具 | 参数 | 说明 |
|---|---|---|
| `save_analysis_session` | `chat_text=''`, `label=''`, `platform='auto'` | 只存指标，不存原文与昵称 |
| `list_analysis_sessions` | `limit=20` | 列出快照 |
| `compare_analysis_sessions` | `baseline_id=''`, `chat_text=''`, `platform='auto'` | 与指定/上一次快照对比 |

## 6. 桌面捕获类（3，仅 Windows）

| 工具 | 参数 | 说明 |
|---|---|---|
| `capture_clipboard` | `duration=10` | 剪贴板监听秒数 |
| `capture_wechat_window` | 无 | 读取微信窗口可见消息 |
| `get_desktop_status` | 无 | 查询平台与捕获能力状态 |

## 7. 系统类（1）

`get_skill_status()` — 返回版本、能力清单、分析器名单、MCP 工具数、`mcp_sdk_generation` 与模块可用性。排障第一步优先调用。

## 缺 SDK 时的行为

未安装 `mcp` 时，模块仍可被导入（工具用占位实现注册），便于 `doctor` 与单元测试自检；实际调用 `run()` 会抛出明确提示：`pip install mcp`。
