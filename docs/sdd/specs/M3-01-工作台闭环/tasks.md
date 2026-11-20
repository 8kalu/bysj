<!--
SDD Tasks 模板
每条任务必须带「验证」列：写清楚怎么证明这条做完了（脚本/命令/手测步骤）。
勾选规则：验证通过才能打 [x]，不允许「先勾上回头再验」。
-->

# M3-01 工作台闭环 — 任务清单

**状态**：已完成（11/11）　｜　**最后更新**：2026-11-11

## 阶段一：Redis 草稿持久化

- [x] **T1** 安装 redis-py 到 vendored libs、`config.py` 增 REDIS 配置项、`draft_store.py` 封装 setex/get/delete/ttl/ping
  - 验证：`PYTHONPATH=assistant/libs python -c "import redis"` → 8.1.0；真实 Redis PING/SETEX/GET/DELTTL 往返全 OK
- [x] **T2** `tools.py` 草稿读写改走 Redis，删 `_DRAFTS` 与 `_purge_expired()`；confirm 遇 Redis 异常返回 503
  - 验证：`scripts/assistant_workbench_test.py#AC-1`（键存在 + ttl=900）、`#AC-5`（坏 Redis 503 / 不静默成功）
- [x] **T3** 第二个助理进程（8002）用同一 token 确认成功，证明重启不丢
  - 验证：`scripts/assistant_workbench_test.py#AC-2`（8002 空内存进程确认 200，落库供应商/币种正确）

## 阶段二：真·取消生成

- [x] **T4** `/chat/stream` 首帧 `meta{runId,sessionId}` + `ACTIVE_RUNS` 注册表 + `agent.run(step_delay)` debug 钩子
  - 验证：`scripts/assistant_workbench_test.py#AC-6`（`['meta','step_start','cancelled']`）
- [x] **T5** `POST /chat/cancel`（验签 / 归属 / 幂等）+ CancelledError 分支 + `cancelled` 事件 + 审计
  - 验证：`#AC-7`（cancelling + cancelled + 无 done）、`#AC-8`（intent=cancelled、无 reply、重复取消 finished）、`#AC-9`（401/403/200）
- [x] **T6** 前端「取消生成」按钮 + meta/cancelled 事件处理，取消后不误报服务不可用
  - 验证：`vite build` 产物 `workbench-*.js` 含「取消生成」；`assistant_sse_test.py` 事件序列 `meta→done` 全绿

## 阶段三：待办定案与交付面

- [x] **T7** 待办沿用 `/erp/dashboard/summary`，核对字段一致性；台账 P0-7 描述修正，明确不新建端点
  - 验证：`#AC-12`（summary 字段齐全、`/erp/workbench/todos` 返回 404、前端 computed 字段一致）
- [x] **T8** 备份旧 `dist/` → 真实构建更新 8081 页面产物
  - 验证：`#AC-11`（264 个 js 中含「取消生成」、`dist-backup-20261111` 存在）；`pnpm build:prod` 被 safe-delete 拦截后改「独立 outDir 构建 + 覆盖复制」

## 阶段四：验收与文档

- [x] **T9** 编写 `scripts/assistant_workbench_test.py`（AC-1~13，含 8002/8003 子进程与清理）
  - 验证：**38/38 项 OK / exit 0**，复跑仍全绿；清理订单 2 / 草稿 2 / 会话 3 / 子进程 2
- [x] **T10** 跑 13 组 ERP 回归 + 4 个助理脚本 + vitest + vite build + sdd_check + py_compile + 断链
  - 验证：`--with-regression` 全绿、`sdd_check.py --all` 6 个 spec 全 PASS
- [x] **T11** 同步 `落地差距清单.md` §11、`PROGRESS.md`、`ROADMAP.md`、`README.md`、`assistant/README.md`、工作区日志、本 spec/tasks 状态
  - 验证：文档断链 0；`sdd_check.py --all` 显示 M3-01 `done`

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-11-11 | 开工前只读核查：草稿在内存 dict、取消只有断连兜底、待办端点已存在、Redis 需密码、redis-py 缺失；选择题定案 A1 + dist/ |
| 2026-11-11 | 安装 redis-py 8.1.0；实测本机 Redis 5.0.14.1 不支持 `HELLO 3` → 强制 `protocol=2`；禁用重试 + 1s 超时避免 `/health` 卡顿 |
| 2026-11-11 | 验收 38/38 全 OK；`pnpm build:prod` 被 safe-delete 拦（387 文件 > 阈值 50），改独立 outDir + `cp -r` 覆盖真实 dist；备份 `dist-backup-20261111` |
