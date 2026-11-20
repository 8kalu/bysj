<!--
SDD Tasks 模板
每条任务必须带「验证」列：写清楚怎么证明这条做完了（脚本/命令/手测步骤）。
勾选规则：验证通过才能打 [x]，不允许「先勾上回头再验」。
-->

# M3-02 RAG 评测集 — 任务清单

**状态**：已完成（9/9）　｜　**最后更新**：2026-11-11

## 阶段一：题库与基线

- [x] **T1** 只读实测语料与检索现状（3 篇 / 16 块 / 无门槛）
  - 验证：`select count(*) from kb_chunk` = 16；`rag.py` 无阈值代码；5 道库外题 4 道有返回
- [x] **T2** 编写 `scripts/eval/questions.jsonl` 30 题（gold 按真实 chunk id）
  - 验证：脚本 schema 校验 0 报错，doc=18 / tool=7 / oob=5
- [x] **T3** 编写 `scripts/eval_rag.py` 并跑**未加闸门**基线
  - 验证：hit@1 88.9%、recall@5 100%、库外误召回 4/5、`last_run.json` 落盘

## 阶段二：闸门与透传

- [x] **T4** 实测三种候选判据，确认只有「命中词元数」可分
  - 验证：分数切不开（库外 3.9 > 合法 2.13）、覆盖率切不开（A2=F2=0.20）、词元数可分（gold≥2 / 库外≤1）
- [x] **T5** `rag.py` 加闸门 + `config.py` 加 `RAG_MIN_MATCH_TERMS`
  - 验证：加闸门后库外 strong 误召回 4 → 0，recall@5 仍 100%
- [x] **T6** `tools.search_docs` 透传 `confidence`/`note`；`agent.py` 提示词第 8 条 + 产物块
  - 验证：`assistant_sse_test.py` 场景 1 strong / 场景 2 weak + 提示块
- [x] **T7** `llm.py` mock 分支按 confidence 拒答
  - 验证：库外问题 reply 变成「制度与合同里没有相关规定」，不再引用撞词条款

## 阶段三：验收

- [x] **T8** `assistant_sse_test.py` 改双场景 + 失败返回 exit 1
  - 验证：改造后两个场景均 exit 0；失败路径会返 1（原为只打印，假绿）
- [x] **T9** 回归 + 文档收口
  - 验证：`assistant_workbench_test.py --with-regression` 51/51；13 组 ERP 零 FAIL；`sdd_check --all` 全 PASS；`py_compile` OK；断链 0

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-11-11 | 30 题评测集 + 检索层基线（hit@1 88.9% / recall@5 100% / MRR 0.935）；相关性闸门（命中词元≥2 判 strong）使库外误召回 4/5 → 0/5；mock 同步拒答；SSE 测试补真退出码。端到端（E 类 7 题）留 P0-6。 |
