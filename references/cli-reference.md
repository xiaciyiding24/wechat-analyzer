# CLI 参考（16 个子命令）

入口：`python scripts/main.py <子命令> [参数]`（从技能根目录执行）。
全局参数 `--debug` 可放在子命令前后任意位置，用于输出完整堆栈。

## 输入类参数约定

| 参数 | 含义 | 约束 |
|---|---|---|
| `--paste` | 从标准输入读取粘贴内容 | 以单独一行 `END` 结束；空内容会被拒绝 |
| `--input PATH` | 读取本地文本/HTML/CSV/JSON 文件 | 自动识别 utf-8-sig → utf-8 → gb18030 |
| `--file PATH` | v1 兼容多格式导入（docx/pdf/json 等） | 需要对应可选依赖 |
| `--platform VALUE` | 手工指定输入格式 | 取值 `auto`/`wechat`/`qq`/`imessage`/`simple`/`wechat_html`/`csv`/`tsv`/`json`/`jsonl` |

仅 `analyze-v2` 与 `predict-v2` 同时支持 `--paste` / `--input` / `--file`；一次只能选一个。

## 1. analyze-v2（主分析命令）

```bash
python scripts/main.py analyze-v2 --paste
python scripts/main.py analyze-v2 --input 聊天记录.txt --platform wechat
python scripts/main.py analyze-v2 --input 聊天.txt --export result.json --html report.html
python scripts/main.py analyze-v2 --paste --markdown r.md --csv r.csv --label 和TA
```

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `--paste` | flag | — | 粘贴输入 |
| `--input PATH` | str | — | 文件输入 |
| `--file PATH` | str | — | v1 兼容导入 |
| `--platform` | str | `auto` | 输入格式 |
| `--export PATH.json` | str | — | 导出全量 JSON |
| `--html PATH.html` | str | — | 单文件离线 HTML 报告 |
| `--markdown PATH.md` | str | — | Markdown 报告 |
| `--csv PATH.csv` | str | — | CSV 指标表（utf-8-sig） |
| `--ai` | flag | — | 追加 AI 洞察（需 Key，无 Key 时降级） |
| `--no-snapshot` | flag | — | 不保存跨会话快照 |
| `--label TEXT` | str | `''` | 快照备注 |

输出：终端报告 + 可选报告文件；默认写入一条会话快照（只存指标）。

## 2. predict-v2（四层融合预测）

```bash
python scripts/main.py predict-v2 --paste --seed 0
python scripts/main.py predict-v2 --input 聊天记录.txt
```

| 参数 | 说明 |
|---|---|
| `--paste` / `--input` / `--file` | 输入源，三选一 |
| `--seed N` | 随机种子；固定后可复现 MiroFish 模拟结果 |

输出：最佳预测（策略 + 内容 + 置信度）+ 备选预测 + 回复时机建议。

## 3. capture（桌面捕获，仅 Windows）

```bash
python scripts/main.py capture --source window --html report.html
python scripts/main.py capture --source clipboard --seconds 30 --markdown r.md
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `--source` | `window` | `window`（微信窗口 UI Automation）或 `clipboard`（剪贴板监听） |
| `--seconds N` | `15` | 剪贴板监听时长 |
| `--export` / `--html` / `--markdown` / `--csv` | — | 报告导出 |
| `--ai` | — | 追加 AI 洞察 |

非 Windows 或微信未运行时给出原因说明并降级；不要静默产出空报告。

## 4. session（跨会话趋势）

```bash
python scripts/main.py session --list --limit 20
python scripts/main.py session --save --label 第一阶段
python scripts/main.py session --compare --id 20261015_1432
```

| 参数 | 说明 |
|---|---|
| `--list` | 列出快照（默认动作） |
| `--save` | 把最近一次分析存成快照 |
| `--compare` | 与上一次快照对比 |
| `--id ID` | 配合 `--compare` 指定基线快照 |
| `--label TEXT` | 快照备注 |
| `--limit N` | 列表条数，默认 20 |

显著性判定：`|Δ| ≥ 1.0` 或变化率 `≥ 10%`。损坏的 JSONL 行与缺 `id` 的行读取时丢弃。

## 5. report-v2（重出报告）

```bash
python scripts/main.py report-v2 --format markdown --output r.md
```

| 参数 | 说明 |
|---|---|
| `--format` | `html`/`markdown`/`md`/`csv`，默认 `html` |
| `--output PATH` | 输出路径，默认运行时数据目录下按时间戳生成 |

## 6. doctor / demo / version / voice

| 命令 | 用途 |
|---|---|
| `doctor` | 环境自检：依赖、配置、目录、编码，逐项给出修复建议 |
| `demo` | 内置示例一键体验，生成 HTML 报告 |
| `version` | 从 `core/version.py` 读取统一版本号 |
| `voice` | 语音/打字交互；TTS 三级降级，无麦克风自动降级文本输入 |

## 7. graph-stats

`python scripts/main.py graph-stats` — 输出本地 MiroFish 图谱统计（SQLite + jieba，零新增依赖）。

## 8. v1.2.0 兼容命令

| 命令 | 常用参数 | 说明 |
|---|---|---|
| `analyze` | `--paste` / `--input` / `--file` | v1 规则分析 |
| `report` | `--report-type html\|pptx\|word\|all`、`--period`、`--chat-id` | v1 多格式报告 |
| `schedule` | `--list` / `--add` / `--remove NAME` / `--enable NAME` / `--disable NAME`、`--name`、`--period`、`--chat-id` | 定时任务 |
| `serve` | `--port N` | Flask Web 界面，仅监听 `127.0.0.1`，无鉴权 |
| `calendar` | `--list` / `--upcoming`、`--days N`、`--type`、`--importance high\|medium\|low` | 日历事件 |

## 9. analyze-batch（v6.1.0 批量分析）

`python scripts/main.py analyze-batch [文件/目录 ...] [--glob DIR] [--pattern *.txt] [--format json markdown csv html] [--output-dir DIR] [--max-files N] [--platform auto]`

| 参数 | 说明 |
|---|---|
| 位置参数 | 多个聊天文件或目录；省略时扫描当前目录 |
| `--glob` / `--pattern` | 补充目录与目录内通配符（默认 `*.txt`） |
| `--format` | 逐文件报告格式，可多选；默认 `json` |
| `--output-dir` | 输出目录，默认 `resolve_data_dir()/batch`（不写技能包） |
| `--max-files` | 文件上限，默认取 `config.batch.max_files`（50） |
| `--platform` | 导入平台，默认 `auto` |

产物：`batch_summary.json` + `batch_summary.md` 聚合摘要（仅指标与高频主题词，不含聊天正文与昵称）；逐文件报告按 `<文件名>_result.json` / `_report.md` / `_metrics.csv` / `_report.html` 落盘。存在失败文件时退出码为 `1`。

## 退出码与错误

| 退出码 | 含义 |
|---|---|
| `0` | 正常结束（可能含降级提示） |
| `1` | 运行异常，已输出中文"原因 + 解决"提示 |
| `130` | 用户 Ctrl+C 取消 |

完整错误映射见 [error-handling.md](error-handling.md)。
