# M3-03 真实LLM联调 — 任务清单

**状态**：进行中（真机已跑第一版 2/7；6 个工具 bug + 判分器漏洞已修，待复跑定分）　｜　**最后更新**：2026-11-11

## 阶段一：可安装性（P2-3）

- [x] **T1** 补 `assistant/requirements.txt`，版本按 `assistant/libs/*.dist-info` 实测锁定，不凭印象
  - 验证：`pip install --dry-run -r assistant/requirements.txt` 解析通过；7 个直接依赖与 libs 实装一致
- [x] **T2** 补 `assistant/.env.example`，变量名与 `config.py` 逐条对应
  - 验证：`grep -o 'os.getenv("[A-Z_]*"' assistant/app/config.py` 与模板逐条比对，0 处不符
  - 实测修掉一处错的：`MAX_STEPS` → 实际读的是 `AGENT_MAX_STEPS`；另补 `DRAFT_KEY_PREFIX`、`TOKEN_CACHE_TTL`
- [x] **T3** `config.py` 加**可选** dotenv 加载；`.gitignore` 忽略 `.env*` 并放行 `.env.example`
  - 验证：无 `.env` 时两实例 `/health` 均 `service=ok`（dotenv 不破坏启动）；`git check-ignore -v assistant/.env` 命中

## 阶段二：端到端评测脚本

- [x] **T4** 修 `assistant/run.ps1` 的 libs 路径（旧写死 `C:\Users\zhanghan\erp-assistant\libs`，该目录**缺 redis**）
  - 验证：改为 `Join-Path $PSScriptRoot "libs"`；`ls assistant/libs/redis` 存在
  - 说明：旧脚本按原样启动必然 `import redis` 失败，属真 bug，非洁癖
- [x] **T5** 编写 `scripts/eval_e2e.py`：环境闸门 + 登录 + 逐题 `/chat/stream` + 硬断言 + 落 `last_e2e.json`
  - 验证：`py_compile` 通过；不配 Key 直跑得 `EXIT=1` 并打印拒绝原因（mock 闸门生效）
- [x] **T6** 无 Key 状态下跑全量回归，确认本轮改动无退化
  - 验证：`assistant_workbench_test.py --with-regression` → **51/51 项 OK**，13 组 ERP 零 FAIL

## 阶段三：真机联调

- [x] **T7** 注入 `DEEPSEEK_API_KEY`（仅环境变量）跑 E 类 7 题，得第一版基线
  - 验证：`scripts/eval_e2e.py` **2/7**，`trace.mock=false`，平均 2790ms / token 29159+1628
  - 备注：注入 Key 的启动命令被安全审批拦截两次，但进程实际已拉起；评测本身不含密钥，直接打本地 HTTP 完成
- [x] **T8** 写 `docs/LLM联调基线-2026-11-11.md`：逐题结果、根因、修复、局限
  - 验证：文档数字与 `scripts/eval/last_e2e.json` 一致
- [x] **T9** 按失败项修工具与提示词（不加硬编码分支）
  - 验证：`assistant_tool_contract_test.py` **16/16**，`overdue_orders`/`purchase_amount` 与 MySQL 逐项一致
  - 修了 3 个真 bug：编号当名称/编码查、`purchase_amount` 不收 period、`overdue_orders` 状态码用反 + 空值比较
- [x] **T12** 排查同类缺陷：找出第 4 个工具 bug（默认分页 20 条 → 逾期单不在样本内）
  - 验证：`overdue_only` 全量扫描 95 张已审核单命中 4 张，单号与库一致；`truncated/note` 按 20/95 正确触发
  - 顺带：行内 `statusLabel` + 前端 `COLUMN_LABELS`（订单号/状态/数量/期望到货），不再把裸字段名给用户看
- [x] **T13** 判分器自测 `scripts/eval_grader_test.py`：数字必须**独立成数**，真值缺失必须判失败
  - 验证：**23/23 全 OK**；`str(4) in reply` 会把「账期 45 天」误判成命中「4 单」，已改 `num_hit()`
- [x] **T14** `eval_e2e.py --truth-only`：不调模型、不要 Key 也能校验 7 题真值
  - 验证：E1/E2/E3/E4/E6 真值全部可算（E1 草稿 73 / E2 账期 45 / E3 库存 2763 / E4 上月 18,590 / E6 逾期 4 单）
- [x] **T15** 修工具「口径不打标」：`query_stock` 补账面/锁定/可用三口径 + 分仓汇总，`query_order_detail` 区分精确/模糊命中
  - 验证：契约测试 **41/41**；库存 2763/70/2693 与库一致、2 仓合计等于总量、`qty=0` 返回 0；工作台闭环 **39/39**；
    完整单号 `matchedBy=exact` 且行数与库一致，`PO2026` → `fuzzy` + 5 候选 + 提示
  - 配套：提示词第 11/12 条、产物块（库存 KPI + 分仓表、模糊命中提示）、判分同时接受账面与可用
- [ ] **T11** 修完复跑 7 题，更新基线 §2 表格（**当前待办**）
  - 命令：`powershell -ExecutionPolicy Bypass -File scripts\llm_eval.ps1`
  - 验证：复跑结果写回 `docs/LLM联调基线-2026-11-11.md`；E1~E4/E6 的数字断言由 `expect_kpi` 自动生效，无需再改题

## 阶段四：文档同步

- [x] **T10** 同步台账 §5/§12、PROGRESS、ROADMAP、README、`assistant/README.md`
  - 验证：`sdd_check.py --all` 全 PASS；文档相对链接断链 0

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-11-11 | T1~T6、T10 完成：requirements/.env.example 补齐、dotenv 可选加载、run.ps1 路径修复、eval_e2e.py 就绪、回归 51/51 |
| 2026-11-11 | T7 真机跑通：E 类 7 题 **2/7**，`trace.mock=false`，均 2790ms；E4 判 ✅ 但数字错（暴露「工具选对≠答案对」） |
| 2026-11-11 | T8 基线文档 `docs/LLM联调基线-2026-11-11.md` 落地，含逐题根因与局限 |
| 2026-11-11 | T9 修 3 个工具 bug（编号解析 / period 未过滤 / overdue 状态码+空值），新增契约测试 16/16，回归 52/52 |
| 2026-11-11 | T12 找到第 4 个 bug（默认分页 20 条截断样本，逾期单一张都不在）；T13 判分器自测 23/23 + `num_hit` 独立成数；T14 离线真值模式；契约测试扩到 **31/31**；dist 干净重建 626→**396 文件 / 18M→7.9M** |
| 2026-11-11 | T15 再修 2 个同类 bug（库存账面/锁定/可用三口径、单号模糊命中当精确），契约 **41/41**、判分器 **26/26**，服务重启后 SSE 两场景通过 |
| — | T11 待复跑（`scripts\llm_eval.ps1`，需交互输入 Key） |
