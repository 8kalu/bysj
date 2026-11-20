# M3-03 真实LLM联调 — 技术方案

## 1. 方案概述

不改业务代码：`llm.py` 已支持 DeepSeek，`config.llm_enabled()` 只看 `DEEPSEEK_API_KEY` 是否为空，
所以联调本质是**注入环境变量 + 用脚本证明它真的生效**。因此本轮改动集中在三处：
① 新增端到端评测脚本 `scripts/eval_e2e.py`（含 mock 拒绝闸门）；② 补 P2-3 的 `requirements.txt` / `.env.example`，
并给 `config.py` 加**可选** dotenv 加载；③ 修 `run.ps1` 里指向旧依赖目录的失效路径。
关键做法是「把 mock 变成跑不出来的错」，否则接真模型后仍可能拿 mock 数据当结论。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | 无 | 无 |
| 后端实体 | 无 | 无 |
| 后端 Service | 无 | 无 |
| 后端接口 | 无（复用 `/health`、`/chat/stream`） | 无 |
| 前端页面 | 无 | 无 |
| 权限菜单 | 无 | 无 |
| 定时/异步 | 无 | 无 |
| 助理配置 | `assistant/app/config.py` | 新增可选 `load_dotenv`（外层 try/except，缺包静默） |
| 助理脚本 | `scripts/eval_e2e.py` | 新增 |
| 助理依赖 | `assistant/requirements.txt`、`assistant/.env.example` | 新增（P2-3） |
| 启动脚本 | `assistant/run.ps1` | 修 libs 路径（旧路径缺 redis，必然启动失败） |
| 仓库根 | `.gitignore` | 忽略 `.env*`，保留 `.env.example` |

## 3. 关键设计决策

### 决策 1：评测断言「工具选择」而不是「回答像不像人话」

- **选择**：7 道 E 类题硬断言 `done.trace.tools` 覆盖 `expect_tools`，另加工具 `status != error`、回答非空。
- **理由**：接真模型后最可能出的错是**该查库却去检索文档**（提示词第 1~2 条），这类错靠肉眼看回答很难发现，
  但 trace 里有确凿证据。回答质量本身没有标准答案，硬断言会变成主观判断。
- **否掉的方案**：用 LLM 当裁判打分——引入第二个不确定源，且当前没有 Key 时无法复现。
- **代价**：只验「做对动作」，不验「说对话」。后者靠基线文档里的人工抽看。

### 决策 2：`llm=mock` 时脚本直接拒绝运行

- **选择**：先读 `/health`，`llm` 不以 `deepseek` 开头就打印原因并 `return 1`；需要自测脚本逻辑时用 `--allow-mock` 显式绕过。
- **理由**：上一轮已经踩过「`assistant_sse_test.py` 只打印不退码 = 假绿」的坑。E 类题在 mock 下**必然全过**
  （mock 不调业务工具但有固定链路），如果不设闸门，这个脚本会变成最危险的那种测试：永远绿。
- **否掉的方案**：靠运行者记得「先配 Key」——不可执行的口头约定。
- **代价**：跑之前必须启动带 Key 的实例，多一步。

### 决策 3：Key 只走环境变量，`.env` 默认不存在

- **选择**：`config.py` 加可选 `load_dotenv`（找不到包或文件都静默），但**本轮不创建 `.env`**；
  `.gitignore` 同时忽略 `.env` 与 `.env.*`，用 `!.env.example` 放行模板。
- **理由**：`load_dotenv` 默认不覆盖已存在变量，所以显式 `$env:` / `export` 永远优先，两种方式不冲突。
  同时满足「Key 不落盘」与「换机器能装能跑」两个目标。
- **否掉的方案**：把 Key 写进 `.env` 图省事——违反用户明确的「不落盘」约束，且一旦误提交就是资损。
- **代价**：每次重启实例都要重新注入（关窗口即失效，反而更安全）。

### 决策 4：E7 允许真实生成草稿

- **选择**：不跳过「给供应商 3000002 下 500 个物料」这题。
- **理由**：`create_po_draft` 的语义就是「只写 Redis 草稿、不落库」，正好用来验证最危险的写操作边界。
  跳过它等于不测最需要测的工具。
- **否掉的方案**：用 Mock 参数替换——那测的就不是真实链路了。
- **代价**：Redis 里会留一条 `erp-ai:draft:*`，900s 后自动过期。

## 4. 实施步骤

1. 核对 `config.py` 现有变量与缺省值，按实际代码写 `requirements.txt`（版本取 `assistant/libs/*.dist-info` 实测）与 `.env.example`。
2. `config.py` 加可选 dotenv 加载；`.gitignore` 忽略 `.env*`；修 `run.ps1` 的 libs 路径。
3. 写 `scripts/eval_e2e.py`：环境闸门 → 登录 → 逐题 `/chat/stream` → 硬断言 → 落 `last_e2e.json` → 退出码。
4. 无 Key 状态下自测：确认脚本拒绝运行（EXIT=1），确认两实例 `/health` 正常、全量回归无退化。
5. **注入 Key 重启实例，跑 `eval_e2e.py` 得第一版真实基线**（本轮因联网授权超时未执行，见 tasks 未完成项）。
6. 把基线数字写进 `docs/LLM联调基线.md`，同步台账 / PROGRESS / ROADMAP。

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1 | `curl /health` 前后对比 | Key 是否真正生效 |
| AC-2 / AC-3 / AC-4 | `scripts/eval_e2e.py`（退出码 0） | 工具选择、mock 标记、工具错误、回答非空 |
| AC-5 | 不配 Key 直接跑脚本，期望 EXIT=1 | mock 闸门 |
| AC-6 | `scripts/eval/last_e2e.json` ↔ 文档数字逐项对照 | 基线可追溯 |
| AC-7 | `assistant_workbench_test.py --with-regression` | 既有 38 项 + 13 组 ERP 回归 |
| AC-8 | `git status` / `git diff` 搜 `sk-` | Key 不入库 |
| AC-9 | 人工逐条比对 `.env.example` 与 `config.py` 变量名 | P2-3 可安装性 |
| AC-10 | `sdd_check.py --all` + `py_compile` + 断链检查 | 工程自检 |

**回归范围**：`config.py` 改动会影响所有导入它的模块，故跑**全量** 13 组 ERP 回归 +
工作台 38 项验收（实测 51/51 OK）。前端无改动，不重建 `dist/`。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| Key 无效 / 欠费 / 429 | 调用 DeepSeek 返回 4xx/5xx | 脚本按题独立，失败题记原始错误；`LLM_TIMEOUT=60` 防挂死 |
| 模型慢导致超时 | 复杂题多步工具调用 | 单题超时 180s，延迟写基线 |
| 模型选错工具 | 提示词约束不足 | 记录后改提示词，不加硬编码分支 |
| 联网命令被安全策略拦截 | 命令行含密钥，需人工授权 | 授权失败即不重试，改用「用户自己注入/再触发一次」的方式 |
| Key 泄漏 | 误写文件或日志 | 只走环境变量；`.gitignore` 兜底；审计不落 Key |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 后端 | 0 | 无改动 |
| 前端 | 0 | 无改动 |
| 数据 | 0 | 无迁移 |
| 测试 | 约 0.5 天 | `eval_e2e.py` 编写 + 闸门自测 + 全量回归 |
| 真机联调 | 约 0.5 天 | 注入 Key、跑 7 题、调提示词、写基线 |
