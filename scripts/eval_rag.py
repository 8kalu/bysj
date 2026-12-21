# -*- coding: utf-8 -*-
"""RAG 评测：跑 30 问评测集，出检索层基线数字（不需要 LLM、不需要 HTTP）。

分工（M3-02 spec §2）：
- 本轮只测**检索层**：文档类命中率 / 召回 / 引用准确率 / 无关问题误召回；
- 业务数据类与端到端要点覆盖需要模型规划，留给 P0-6 真实 Key 到位后的 `--llm` 阶段（本脚本先校验工具名存在）。

用法：
    python scripts/eval_rag.py                     # 跑全部，打印表格
    python scripts/eval_rag.py --json out.json     # 结果落盘
    python scripts/eval_rag.py --top-k 3           # 改召回深度
    python scripts/eval_rag.py --sweep             # 输出拒答阈值扫描表

退出码：0 = 全部通过（文档类 hit@1 达阈值、无关题不误召回）；1 = 有题不达标。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "assistant"))
sys.path.insert(0, str(PROJECT / "assistant" / "libs"))

DEFAULT_QUESTIONS = PROJECT / "scripts" / "eval" / "questions.jsonl"
DEFAULT_JSON = PROJECT / "scripts" / "eval" / "last_run.json"

# 收口门槛（M3-02 AC-4/AC-5）
MIN_RECALL5 = 0.90
MIN_HIT1 = 0.70          # 文档类 top1 命中率
MAX_OOB_FALSE_HIT = 0    # 无关问题允许的误召回题数


def load_questions(path: pathlib.Path) -> list[dict]:
    items: list[dict] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"[错误] questions.jsonl 第 {lineno} 行不是合法 JSON：{exc}") from exc
    return items


def check_schema(items: list[dict]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for it in items:
        qid = it.get("id")
        if not qid:
            errors.append("存在缺少 id 的题")
            continue
        if qid in seen:
            errors.append(f"id 重复：{qid}")
        seen.add(qid)
        kind = it.get("kind")
        if kind not in ("doc", "tool", "oob"):
            errors.append(f"{qid} kind 非法：{kind}")
        if kind == "doc":
            gold = it.get("gold_chunks") or []
            if not gold:
                errors.append(f"{qid} 文档类必须给 gold_chunks")
            if (it.get("min_gold") or 1) > len(gold):
                errors.append(f"{qid} min_gold 大于 gold_chunks 数量")
        if kind == "tool" and not (it.get("expect_tools") or it.get("expect_tools_any")):
            errors.append(f"{qid} 业务数据类必须给 expect_tools 或 expect_tools_any")
        if kind == "oob" and (it.get("gold_chunks") or []):
            errors.append(f"{qid} 知识库外题目不应给 gold_chunks")
    return errors


def eval_doc(item: dict, search, top_k: int) -> dict:
    hits = search(item["question"], top_k)
    ids = [h["chunk_id"] for h in hits]
    gold = set(item["gold_chunks"])
    ranks = [i + 1 for i, cid in enumerate(ids) if cid in gold]
    first_rank = min(ranks) if ranks else 0
    return {
        "id": item["id"],
        "kind": "doc",
        "rank": first_rank,
        "hit1": first_rank == 1,
        "hit3": 0 < first_rank <= 3,
        "recall": len(gold & set(ids)) / len(gold),
        "precision": (len(gold & set(ids)) / len(ids)) if ids else 0.0,
        "mrr": (1.0 / first_rank) if first_rank else 0.0,
        "gold_hit": len(gold & set(ids)),
        "gold_total": len(gold),
        # 闸门标记：top1 是否被判为 strong（可直接引用）
        "confidence": hits[0]["confidence"] if hits else "none",
        "anyStrong": any(h["confidence"] == "strong" for h in hits),
        "top": [{"chunkId": cid, "score": round(hits[i]["score"], 2),
                 "matchedTerms": hits[i].get("matched_terms", 0),
                 "confidence": hits[i].get("confidence", "")} for i, cid in enumerate(ids)],
        "top1Score": round(hits[0]["score"], 2) if hits else 0.0,
    }


def eval_oob(item: dict, search, top_k: int) -> dict:
    hits = search(item["question"], top_k)
    strong = [h for h in hits if h["confidence"] == "strong"]
    return {
        "id": item["id"],
        "kind": "oob",
        # 判 FAIL 的口径：返回了被判为 strong 的条款（可被模型当依据）＝误召回
        "falseHit": len(strong) > 0,
        "strongCount": len(strong),
        "returned": len(hits),
        "top1Score": round(hits[0]["score"], 2) if hits else 0.0,
        "top": [{"chunkId": h["chunk_id"], "score": round(h["score"], 2),
                 "matchedTerms": h.get("matched_terms", 0),
                 "confidence": h.get("confidence", "")} for h in hits],
    }


def eval_tool(item: dict, known_tools: set[str]) -> dict:
    expect = item.get("expect_tools") or []
    expect_any = item.get("expect_tools_any") or []
    forbid = item.get("forbid_tools") or []
    missing = sorted(set(expect + expect_any + forbid) - known_tools)
    return {
        "id": item["id"],
        "kind": "tool",
        "expectTools": expect,
        "expectToolsAny": expect_any,
        "forbidTools": forbid,
        "missing": missing,
        "skipped": True,
        "reason": "需模型规划，留待 P0-6 真实 Key 后跑端到端（--llm 阶段）",
    }


def sweep_threshold(docs: list[dict], oobs: list[dict], scores: list[float]) -> list[dict]:
    """扫描「低于该分直接判无可信答案」的阈值，看对召回与误召回的影响。"""
    rows = []
    for t in scores:
        kept_doc_hits = 0
        for d in docs:
            # 只用本地已记录的 top 列表，避免重复检索
            if any(s["score"] >= t for s in d["top"]):
                kept_doc_hits += 1
        oob_false = sum(1 for o in oobs if any(s["score"] >= t for s in o["top"]))
        rows.append({
            "threshold": round(t, 2),
            "docWithHit": kept_doc_hits,
            "docRecall": round(kept_doc_hits / len(docs), 3) if docs else 0.0,
            "oobFalseHit": oob_false,
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description="RAG 检索层评测")
    ap.add_argument("--questions", type=pathlib.Path, default=DEFAULT_QUESTIONS)
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--json", type=pathlib.Path, default=DEFAULT_JSON)
    ap.add_argument("--sweep", action="store_true", help="输出拒答阈值扫描表")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    items = load_questions(args.questions)
    errors = check_schema(items)
    if errors:
        for e in errors:
            print(f"[题目集错误] {e}")
        return 1

    from app import rag, tools  # noqa: E402  延迟导入，--help 不连库

    known_tools = {s["function"]["name"] for s in tools.schemas()}

    def search(q: str, k: int) -> list[dict]:
        return [h.to_dict() for h in rag.retriever.search(q, k)]

    results: list[dict] = []
    for it in items:
        if it["kind"] == "doc":
            results.append(eval_doc(it, search, args.top_k))
        elif it["kind"] == "oob":
            results.append(eval_oob(it, search, args.top_k))
        else:
            results.append(eval_tool(it, known_tools))

    docs = [r for r in results if r["kind"] == "doc"]
    oobs = [r for r in results if r["kind"] == "oob"]
    toolr = [r for r in results if r["kind"] == "tool"]

    agg = {
        "total": len(results),
        "docCount": len(docs),
        "oobCount": len(oobs),
        "toolCount": len(toolr),
        "hit1": round(sum(r["hit1"] for r in docs) / len(docs), 3) if docs else 0.0,
        "hit3": round(sum(r["hit3"] for r in docs) / len(docs), 3) if docs else 0.0,
        "recall": round(sum(r["recall"] for r in docs) / len(docs), 3) if docs else 0.0,
        "precision": round(sum(r["precision"] for r in docs) / len(docs), 3) if docs else 0.0,
        "mrr": round(sum(r["mrr"] for r in docs) / len(docs), 3) if docs else 0.0,
        "oobFalseHit": sum(1 for r in oobs if r["falseHit"]),
        "oobTopScoreMax": max((r["top1Score"] for r in oobs), default=0.0),
        "docTopScoreMin": min((r["top1Score"] for r in docs if r["top1Score"] > 0), default=0.0),
        "docTopScoreMedian": round(statistics.median([r["top1Score"] for r in docs]), 2) if docs else 0.0,
        "docStrongRate": round(sum(1 for r in docs if r["confidence"] == "strong") / len(docs), 3) if docs else 0.0,
        "missingTools": sum(1 for r in toolr if r["missing"]),
        "topK": args.top_k,
    }

    # ---------------- 输出
    print(f"\n===== RAG 检索层评测（top_k={args.top_k}，语料 3 篇 / 16 条款块）=====\n")
    print(f"{'题号':<5}{'类别':<10}{'结果':<30}{'置信':<8}{'top1分':>8}")
    print("-" * 64)
    for r, it in zip(results, items):
        if r["kind"] == "doc":
            mark = "OK" if r["hit1"] else ("部分" if r["gold_hit"] else "MISS")
            detail = f"{mark} rank={r['rank'] or '-'} recall={r['gold_hit']}/{r['gold_total']}"
            conf = r["confidence"]
        elif r["kind"] == "oob":
            detail = "OK(未误召回)" if not r["falseHit"] else f"FAIL 误召回{r['strongCount']}条"
            conf = "weak" if not r["falseHit"] else "strong"
        else:
            detail = "SKIP(需LLM)" if not r["missing"] else f"FAIL 工具名不存在:{r['missing']}"
            conf = "-"
        print(f"{r['id']:<5}{it['category']:<10}{detail:<30}{conf:<8}{r.get('top1Score', 0):>8}")

    print("\n----- 汇总 -----")
    print(f"文档类 {agg['docCount']} 题：hit@1={agg['hit1']:.1%}  hit@3={agg['hit3']:.1%}  "
          f"recall@{args.top_k}={agg['recall']:.1%}  检索精确率(precision@{args.top_k})={agg['precision']:.1%}  MRR={agg['mrr']:.3f}")
    print(f"知识库外 {agg['oobCount']} 题：可被当依据的误召回 {agg['oobFalseHit']} 题（top1 最高分 {agg['oobTopScoreMax']}）")
    print(f"相关性闸门：文档类 top1 判 strong {agg['docStrongRate']:.1%}；"
          f"库外题 strong 命中 {agg['oobFalseHit']}/{agg['oobCount']}")
    print(f"业务数据 {agg['toolCount']} 题：本轮 SKIP（需模型规划），工具名缺失 {agg['missingTools']} 个")
    print(f"文档类 top1 分数：最低 {agg['docTopScoreMin']} / 中位 {agg['docTopScoreMedian']}")

    if args.sweep:
        scores = sorted({round(r["top1Score"], 1) for r in docs} | {round(r["top1Score"], 1) for r in oobs})
        print("\n----- 拒答阈值扫描（低于阈值视为查不到）-----")
        print(f"{'阈值':>6}{'文档有命中':>12}{'文档召回':>10}{'无关误召回':>12}")
        for row in sweep_threshold(docs, oobs, scores):
            print(f"{row['threshold']:>6}{row['docWithHit']:>12}{row['docRecall']:>10.1%}{row['oobFalseHit']:>12}")

    if args.verbose:
        print("\n----- 明细 -----")
        for r in results:
            print(json.dumps(r, ensure_ascii=False))

    payload = {
        "generatedAt": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "topK": args.top_k,
        "aggregate": agg,
        "results": results,
        "questions": str(args.questions),
    }
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果已写入 {args.json}")

    # ---------------- 收口判定
    fails = []
    if agg["hit1"] < MIN_HIT1:
        fails.append(f"hit@1 {agg['hit1']:.1%} < 门槛 {MIN_HIT1:.0%}")
    if args.top_k == 5 and agg["recall"] < MIN_RECALL5:
        fails.append(f"recall@5 {agg['recall']:.1%} < 门槛 {MIN_RECALL5:.0%}")
    if agg["oobFalseHit"] > MAX_OOB_FALSE_HIT:
        fails.append(f"无关题误召回 {agg['oobFalseHit']} > 允许 {MAX_OOB_FALSE_HIT}")
    if agg["missingTools"]:
        fails.append(f"{agg['missingTools']} 道题引用了不存在的工具")

    if fails:
        print("\n[未达标] " + "；".join(fails))
        return 1
    print(f"\n[达标] hit@1 {agg['hit1']:.1%} ≥ {MIN_HIT1:.0%}；无关题误召回 {agg['oobFalseHit']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
