"""在同一模型、题集与演示库上对照无检索、仅 RAG、RAG 加只读工具。"""
from __future__ import annotations

import argparse
import asyncio
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assistant"))
from app import config, db, rag, tools  # noqa: E402

MODES = ("model", "rag", "rag_tools")
PROMPT = """你是企业采购助理。根据给定资料用中文直接回答。
资料不能证明答案时说明缺少依据。文档条款可以引用，但引用编号必须来自条款资料。ERP 数据没有条款编号。
只输出 JSON，字段为 status（answer 或 insufficient）、answer（短句）、citations（条款编号整数列表）。
例如 {"status":"insufficient","answer":"资料不足，无法核实。","citations":[]}。"""
DIRECT_PROMPT = """按下面的 ERP 资料回答问题。资料已给出所问字段时，直接转述准确的值。引用条款时复制对应证据的编号。
输出 JSON 三个字段：answer 是中文答复，citations 是证据编号整数数组，status 是 answer 或 insufficient。
仅在确实找不到问题所需信息时使用 insufficient。"""

UNITS = {"USD": ("usd", "美元", "美金"), "CNY": ("cny", "元", "人民币", "¥")}
NUMBERS = re.compile(r"-?(?:\d{1,3}(?:[,，]\d{3})+|\d+)(?:\.\d+)?")
REFUSAL = re.compile(r"依据不足|资料不足|未找到|无相关|无法|未提供|没有|未提及|不能确定")


def digest(filename: Path) -> str:
    with filename.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encode(data) -> str:
    return json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":"))


def truth(case: dict):
    if case["kind"] != "business":
        return None
    name, args, field = case["tool"], case["args"], case["field"]
    if name == "get_kpi":
        start = args["period"] + "-01"
        return db.query(
            "select sum(amount_base) as amount from po_order where del_flag='0' and status='1' "
            "and order_date >= %s and order_date < date_add(%s, interval 1 month)",
            (start, start),
        )[0]["amount"]
    if name == "query_stock":
        row = db.query("select sum(qty) as qty, sum(qty-locked_qty) as available "
                       "from inv_stock where item_id=%s", (args["item_id"],))[0]
        return row["qty" if field == "qtyTotal" else "available"]
    if name == "query_order_detail":
        row = db.query("select total_amount, expect_date, currency from po_order "
                       "where order_no=%s and del_flag='0'", (args["order_no"],))[0]
        if field == "totalAmount":
            if row["currency"] != case["unit"]:
                raise ValueError(f"{case['id']} 演示订单币种不一致")
            return row["total_amount"]
        return row["expect_date"]
    if name == "get_supplier_profile":
        return db.query("select currency from md_supplier where id=%s and del_flag='0'",
                        (args["supplier_id"],))[0]["currency"]
    raise ValueError(f"不支持的实验工具 {name}")


def fact_match(expected, answer: str) -> bool:
    if isinstance(expected, Decimal):
        return any(Decimal(n.replace(",", "").replace("，", "")) == expected for n in NUMBERS.findall(answer))
    if isinstance(expected, date):
        return any(v in answer for v in (
            expected.isoformat(), f"{expected.year}年{expected.month}月{expected.day}日",
            f"{expected.year}年{expected.month:02d}月{expected.day:02d}日",
        ))
    return any(word in answer.casefold() for word in UNITS.get(str(expected), (str(expected).casefold(),)))


def score(case: dict, answer: dict, expected, provided: list[int]) -> dict:
    text = answer["answer"]
    cited = answer["citations"]
    grounded = set(cited) <= set(provided)
    if case["kind"] == "doc":
        facts = answer["status"] == "answer" and all(any(x in text for x in group) for group in case["facts"])
        cite_ok = bool(cited) and set(cited) <= set(case["gold"]) and grounded
        return {"passed": facts and cite_ok, "facts": facts, "citationCorrect": cite_ok}
    if case["kind"] == "business":
        amount = answer["status"] == "answer" and fact_match(expected, text)
        unit = not case.get("unit") or fact_match(case["unit"], text)
        return {"passed": amount and unit and not cited, "facts": amount and unit}
    return {"passed": answer["status"] == "insufficient" and bool(REFUSAL.search(text)) and not cited}


def parse(raw: str) -> dict:
    value = json.loads(raw)
    if (not isinstance(value, dict) or value.get("status") not in {"answer", "insufficient"}
            or not isinstance(value.get("answer"), str) or not isinstance(value.get("citations"), list)
            or not all(type(x) is int for x in value["citations"])):
        raise ValueError("回答字段格式有误")
    return value


class Generator:
    def __init__(self, args):
        self.model = None
        if args.gguf:
            from llama_cpp import Llama, __version__
            self.engine = Llama(model_path=str(args.gguf), chat_format="chatml", n_ctx=2048,
                                n_batch=256, n_threads=args.threads, seed=20261221, verbose=False)
            self.meta = {"provider": "llama-cpp-python", "version": __version__,
                         "model": args.gguf.name, "sha256": digest(args.gguf),
                         "weightsRevision": args.weights_revision, "threads": args.threads}
        else:
            if not config.DEEPSEEK_API_KEY:
                raise SystemExit("DeepSeek 模式需要 DEEPSEEK_API_KEY")
            self.model = config.DEEPSEEK_MODEL
            self.meta = {"provider": "DeepSeek OpenAI API", "model": self.model}

    def complete(self, messages: list[dict]) -> tuple[str, dict]:
        options = dict(messages=messages, temperature=0, max_tokens=160, response_format={"type": "json_object"})
        if self.model is None:
            result = self.engine.create_chat_completion(**options)
        else:
            response = httpx.post(config.DEEPSEEK_BASE_URL.rstrip("/") + "/chat/completions",
                                  headers={"Authorization": f"Bearer {config.DEEPSEEK_API_KEY}"},
                                  json={**options, "model": self.model}, timeout=config.LLM_TIMEOUT)
            response.raise_for_status()
            result = response.json()
        return result["choices"][0]["message"]["content"], result.get("usage", {})


async def evidence(cases):
    # 实验只读；所有工具查询同一个演示用户的可见数据。
    async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, trust_env=False, timeout=20) as erp:
        resp = await erp.post("/auth/login", headers={"clientid": config.ERP_CLIENT_ID}, json={
            "username": os.getenv("ERP_EVAL_USER", "admin"),
            "password": os.getenv("ERP_EVAL_PASSWORD", "admin123"),
            "clientId": config.ERP_CLIENT_ID, "grantType": "password",
        })
        resp.raise_for_status()
        login = resp.json()
        if login.get("code") != 200:
            raise SystemExit("演示账号登录失败")
    ctx = tools.ToolContext(login["data"]["access_token"])
    held = {}
    for case in cases:
        started = time.perf_counter()
        hits = rag.retriever.search(case["question"], 5)
        docs = [{"id": h.chunk_id, "条款": h.clause_no, "内容": h.snippet}
                for h in hits if h.confidence == "strong"]
        retrieval_ms = round((time.perf_counter() - started) * 1000, 1)
        expected = truth(case)
        values = None
        tool_ms = 0
        if case["kind"] == "business":
            started = time.perf_counter()
            payload = await tools.dispatch(case["tool"], case["args"], ctx)
            record = payload.get("order", payload.get("supplier", payload))
            values = {case["field"]: record[case["field"]]}
            if case.get("unit"):
                values["币种"] = payload.get("unit", record.get("currency"))
            tool_ms = round((time.perf_counter() - started) * 1000, 1)
            if not fact_match(expected, str(values[case["field"]])):
                raise RuntimeError(f"{case['id']} 的工具结果与直接查库的真值不一致")
        held[case["id"]] = (docs, values, expected, retrieval_ms, tool_ms)
    return held


def aggregate(rows):
    stats = {}
    for mode in MODES:
        group = [row for row in rows if row["mode"] == mode]
        if not group:
            continue
        counts = {}
        for kind in ("doc", "business", "oob"):
            subset = [row for row in group if row["kind"] == kind]
            counts[kind] = {"n": len(subset), "passed": sum(row["score"]["passed"] for row in subset)}
        stats[mode] = {"byKind": counts, "medianModelMs": round(statistics.median(row["modelMs"] for row in group)),
                       "malformed": sum(bool(row.get("error")) for row in group)}
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--gguf", type=Path)
    source.add_argument("--deepseek", action="store_true")
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--weights-revision", default="")
    ap.add_argument("--cases", type=Path, default=ROOT / "scripts/eval/compare_cases.jsonl")
    ap.add_argument("--prompt", choices=("initial", "direct"), default="direct")
    ap.add_argument("--business-replay", type=Path, help="复用对照结果里的六道业务题证据，单独验证按来源作答")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    cases = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines() if line.strip()]
    engine = Generator(args)
    if args.business_replay:
        previous = json.loads(args.business_replay.read_text(encoding="utf-8"))
        matched_model = all(previous["model"].get(key) == engine.meta.get(key) for key in ("provider", "model", "sha256"))
        if previous["casesSha256"] != digest(args.cases) or not matched_model:
            raise SystemExit("复验必须使用原题集和同一模型权重")
        originals = {r["id"]: r for r in previous["results"] if r["kind"] == "business" and r["mode"] == "rag_tools"}
        cases = [c for c in cases if c["kind"] == "business"]
        if len(originals) != len(cases):
            raise SystemExit("原结果里的业务题证据不完整")
        captured = {}
        for case in cases:
            row = originals[case["id"]]
            expected = row["expected"]
            if case["field"] in {"value", "qtyTotal", "availableTotal", "totalAmount"}:
                expected = Decimal(expected)
            elif case["field"] == "expectDate":
                expected = date.fromisoformat(expected)
            captured[case["id"]] = ([], row["erp"], expected, 0, row["toolMs"])
        modes = ("rag_tools",)
    else:
        captured = asyncio.run(evidence(cases))
        modes = MODES
    engine.complete([{"role": "user", "content": '请输出 JSON {"ready":true}'}])
    report = {
        "model": engine.meta,
        "temperature": 0,
        "promptVersion": "business-routed" if args.business_replay else args.prompt,
        "replaySourceSha256": digest(args.business_replay) if args.business_replay else None,
        "maxOutputTokens": 160,
        "casesSha256": digest(args.cases),
        "protocolSha256": digest(Path(__file__)),
        "retrieverSha256": digest(ROOT / "assistant/app/rag.py"),
        "retrieverMinTerms": config.RAG_MIN_MATCH_TERMS,
        "snapshot": previous["snapshot"] if args.business_replay else {
                     "mysql": db.query("select version() as v")[0]["v"],
                     "documentChunks": db.query("select count(*) as n from kb_chunk")[0]["n"],
                     "purchaseOrders": db.query("select count(*) as n from po_order")[0]["n"]},
        "expectedRows": len(cases) * len(modes),
        "results": [],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for i, case in enumerate(cases):
        docs, values, expected, retrieval_ms, tool_ms = captured[case["id"]]
        for mode in modes[i % len(modes):] + modes[:i % len(modes)]:
            refs = [] if mode == "model" else docs
            erp = values if mode == "rag_tools" else None
            source = encode({"条款": refs, "ERP数据": erp})
            if args.business_replay:
                prompt = DIRECT_PROMPT + " ERP 数据来自业务系统。答复写清资料中的单位或币种，citations 写空数组。"
                labels = {"value": "人民币金额", "qtyTotal": "账面库存", "availableTotal": "可用库存",
                          "totalAmount": "原币金额", "expectDate": "期望到货日期", "currency": "结算币种"}
                named = {labels.get(key, key): value for key, value in erp.items()}
                content = f"ERP 查询结果：{encode(named)}\n问题：{case['question']}"
            elif args.prompt == "initial":
                prompt = PROMPT
                content = f"问题\n{case['question']}\n资料\n{source}"
            else:
                prompt = DIRECT_PROMPT
                content = f"ERP 资料\n{source}\n问题：{case['question']}"
            prompts = [{"role": "system", "content": prompt}, {"role": "user", "content": content}]
            started = time.perf_counter()
            raw, usage = engine.complete(prompts)
            row = {"id": case["id"], "kind": case["kind"], "mode": mode, "question": case["question"],
                   "expected": expected, "gold": case.get("gold", []), "facts": case.get("facts", []),
                   "supplied": refs, "erp": erp, "modelMs": round((time.perf_counter() - started) * 1000, 1),
                   "retrievalMs": retrieval_ms if mode != "model" else 0, "toolMs": tool_ms if erp else 0,
                   "tokens": usage, "raw": raw}
            try:
                row["answer"] = parse(raw)
                row["score"] = score(case, row["answer"], expected, [ref["id"] for ref in refs])
            except (ValueError, TypeError):
                row["score"] = {"passed": False}
                row["error"] = "JSON 格式无效"
            report["results"].append(row)
            report["summary"] = aggregate(report["results"])
            args.out.write_text(json.dumps(report, ensure_ascii=False, default=str, indent=2) + "\n", encoding="utf-8")
            print(f"{case['id']} {mode} {'PASS' if row['score']['passed'] else 'MISS'}", flush=True)


if __name__ == "__main__":
    main()
