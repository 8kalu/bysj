<!--
SDD Tasks 模板
每条任务必须带「验证」列：写清楚怎么证明这条做完了（脚本/命令/手测步骤）。
勾选规则：验证通过才能打 [x]，不允许「先勾上回头再验」。
-->

# M2-06 助理侧设防 — 任务清单

**状态**：已完成（13/13）　｜　**最后更新**：2026-11-11

## 阶段一：数据与后端

- [x] **T1** 实测确认后端汇率兜底与助理侧 5 洞现状，记录证据到 spec §0
  - 验证：`GET /erp/supplier/list?supplierId=3000002` 返回 3000001/CNY；`itemId` 过滤同样失效；JWT HS256 验签成立；`assistant_draft_test.py` 基线单落为 CNY/3000001
- [x] **T2** 新建 `ErpRateRule.java`，`PurchaseOrderService.create()` / `SalesOrderService.create()` 加外币汇率硬校验
  - 验证：`mvn package` BUILD SUCCESS；真实 API 外币缺汇率/0/1/币种缺省均拒绝，CNY+1 正常
- [x] **T3** 重新打包 jar 并重启 8080
  - 验证：`/auth/login` 200、`/erp/po/list` 200；13 组回归零 FAIL

## 阶段二：助理侧

- [x] **T4** `config.py` 新增 `ERP_JWT_SECRET` / `ALLOWED_ORIGINS` / `ENABLE_DEBUG_TOOLS` / `TOKEN_CACHE_TTL`
  - 验证：8000 与 8001 两个实例配置不同，`/debug/tool` 分别 200 / 404
- [x] **T5** 新建 `auth.py`：HS256 验签 + ERP 活跃校验 + 30 秒缓存 + 身份辅助函数
  - 验证：合法 token 返回 userId；篡改签名 401；退出登录后合法签名 token 401
- [x] **T6** `tools.py` 主数据改精确端点，新增 `exchange_rate` 与草稿 `exchangeRate/amountBase/lastRate`
  - 验证：`assistant_guard_test.py#AC-1` 草稿与落库 DB 双向一致；`#AC-6` lastRate=7.12
- [x] **T7** `main.py` 收口 CORS 白名单、全路由鉴权、confirm 汇率与归属、audit 过滤、debug 开关
  - 验证：`#AC-9~14` 全部 OK（401 / 403 / 404 / 归属 / CORS）
- [x] **T8** `agent.py` 草稿产物块补汇率字段，SYSTEM_PROMPT 补汇率规则
  - 验证：草稿 block 含 `exchangeRate/amountBase/lastRate`；SSE 事件序列不变，`assistant_sse_test.py` 全绿

## 阶段三：前端

- [x] **T9** `workbench/index.vue` 草稿块显示币种/汇率/本位币，外币草稿可编辑汇率并随确认提交
  - 验证：`vite build` 独立 outDir EXIT=0，产物 `workbench-*.js` 含「汇率（确认前可改）」「本位币」

## 阶段四：验收

- [x] **T10** 编写 `scripts/assistant_guard_test.py`（AC-1~15 + 回归编排）
  - 验证：`38 项全 OK / exit 0`，`--with-regression` 为 `50/50 全 OK`；复跑仍全绿，造数单自动清理
- [x] **T11** 适配既有 3 个助理脚本（合法 token + 外币汇率 + `/audit` 带 token）
  - 验证：`assistant_smoke_test.py` / `assistant_draft_test.py` / `assistant_sse_test.py` 全绿
- [x] **T12** 跑 13 组 ERP 回归 + 双币守门 + `vitest` + `vite build` + `mvn package` + `sdd_check.py --all`
  - 验证：零 FAIL；5 个 spec 全 PASS；`vitest` 16 项；文档断链 0
- [x] **T13** 同步台账 §10、PROGRESS、ROADMAP、README、需求基线、docs/06、SDD 状态 done、工作区日志
  - 验证：`python scripts/sdd_check.py --all` 通过；台账下一轮指向 P0-7

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-11-11 | 开工前实测：`supplierId`/`itemId` 列表过滤不生效、草稿供应商被静默替换、`main.py:213` 硬编码汇率 1、后端 `BigDecimal.ONE` 兜底、助理 5 洞；后端 JWT 标准 HS256 验签成立 |
| 2026-11-11 | 首次打包 `BUILD FAILURE`：Maven 默认 `JAVA_HOME` 指向 jdk-17，编译目标 21 → 显式 `JAVA_HOME=jdk-21` 后 BUILD SUCCESS |
| 2026-11-11 | 验收首跑 37/38：CORS 预检返回纯文本 `OK`，脚本当 JSON 解析导致假 FAIL → 非 JSON 响应保留原文后 38/38 |
| 2026-11-11 | 修掉 4 个真问题：① 主数据过滤静默失效 ② 三条路径都能造 rate=1 脏单 ③ JWT 只 base64 不验签且无过期校验 ④ 验收脚本 CORS 假 FAIL |
| 2026-11-11 | 最终：验收 38 项全 OK、含 12 组回归 50/50 全 OK、`mvn package` BUILD SUCCESS、`vite build` EXIT=0、`vitest` 16 项全绿、`sdd_check.py --all` 5 个 spec 全 PASS |
