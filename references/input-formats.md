# 输入格式与解析规则

## 支持的输入形态

| 形态 | 入口 | 说明 |
|---|---|---|
| 直接粘贴 | `--paste` | 从微信窗口复制的文本；以单独一行 `END` 结束 |
| 文本文件 | `--input PATH` | txt / html / csv / json / jsonl；编码自动识别 |
| 多格式文件 | `--file PATH` | v1 兼容：docx / pdf / json 等，需对应可选依赖 |
| 结构化容器 | `--input PATH` 或粘贴 | 微信官方 HTML 导出、CSV 表格、JSON 数组/JSONL |
| 桌面捕获 | `capture` | 微信窗口读取或剪贴板监听，仅 Windows |

平台标识：`auto`（默认）、`wechat`、`wework`、`qq`、`imessage`、`sms`、`email`、`simple`、`wechat_html`、`csv`、`tsv`、`json`、`jsonl`。CLI 的 `--platform` 接受其中 `auto`/`wechat`/`qq`/`imessage`/`simple`/`wechat_html`/`csv`/`tsv`/`json`/`jsonl`。

## 行式文本解析规则（`scripts/data_manager.py`）

1. **行首时间戳先剥离**：`2024-01-15 14:32:15 张三: 你好` 正确识别发送者为"张三"，不会切成 `2024-01-15 14`。
2. **支持的写法**：`[时间] 发送者: 内容`、`时间 | 发送者 | 内容`、`发送者: 内容`。
3. **装饰行丢弃**：纯时间戳分隔行、`———`、`***` 等不是消息。
4. **名字长度上限 30 字**：避免把整段正文误认成昵称。
5. **正文冒号不误切**：`他说：你好` 中的冒号不会被当成名字分隔符。
6. **裸行算"我"说的**：没有发送者前缀的行默认归属 self。这是刻意约定，不要通过 `unknown` 通道绕过。
7. **self/other 唯一口径**：`core.message.is_self_sender()` 只做整名匹配；`我`、`self` 算自己，`我的天`、`我们自己` 不算。

## 容器导入规则（`scripts/data_source_importer.py`）

- HTML / CSV / JSON / JSONL 走多源导入器，返回成功且非空时使用；不再把几百行标签当成一条巨型消息。
- 识别为 `text:*` / `simple` / `unknown` 时一律退回逐行解析，守住"裸行算我说的"约定。
- 续行消息自动合并；JSONL 每行一条；JSON 数组整体导入。
- `import_export.max_line_length = 0` 表示不截断（>100 字的裸行不再被静默丢弃）。

## 编码

按 `utf-8-sig` → `utf-8` → `gb18030` 顺序自动检测。非 UTF-8 时终端会提示已转换。仍失败时用编辑器另存为 UTF-8，不要手工猜编码反复试。

## 常见陷阱

| 现象 | 原因 | 处理 |
|---|---|---|
| 发送者全是 `unknown` | 使用了旧版解析或手工指定错平台 | 用 `analyze-v2 --paste`，或 `--platform wechat` |
| "你的消息" 恒为 0 | 自行实现了 self 判定 | 统一调用 `is_self_sender()`，不要认昵称前缀 |
| 分析结果只有 1 条消息 | 把 HTML 源码当行式文本喂进去 | 走容器导入通道（`--input`） |
| 群聊结论失真 | 所有非 self 被折成单一 `other` | 确认发送者昵称被正确解析，≥3 人自动启用群聊分析 |
| 话题词认不出 | 未安装 jieba 或专名未登录词表 | `pip install jieba`；无 jieba 时按内置词表最长匹配并降低置信度解读 |
| 消息数太多 | 单次 > 500 条 | 分段分析后再用 `session --compare` 对趋势 |
| 无发送者的散文 | 被判成 unknown | 交给逐行解析，裸行默认算 self |
