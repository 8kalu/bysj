# -*- coding: utf-8 -*-
"""端到端评测：E 类 7 道「业务数据」题（真实 LLM + 工具调用）。

与 eval_rag.py 的分工：
- eval_rag.py 只测**检索层**（不需要 API Key），跑 hit@1 / recall / 库外误召回；
- 本脚本测**整条链路**（必须配置 DEEPSEEK_API_KEY），判断模型是否会选对工具、
  工具是否报错、回答是否空转或退化成「模拟模式」话术。

判定（全部硬断言，不做加权）：
1. 服务端 /health 的 llm 必须是 deepseek —— 否则拒绝运行，避免用 mock 跑出假分数；
   （确需自测脚本逻辑时加 --allow-mock）
2. trace.mock 必须为 false；
3. trace.tools 必须覆盖题目 expect_tools 的全部工具名；
4. 任一工具 status 不得为 error；
5. 回答非空、长度 ≥ 8，且不含「模拟模式」字样；
6. 题目若给了 expect_answer_any，回答至少命中其中一个关键词；
7. 题目若给了 expect_kpi，回答里的**数字必须与 MySQL 真值一致**（真值由本脚本独立查询，
   不经过被测工具，避免自证）；overdue 题还要求点名至少 1 张真实逾期单号。

第 7 条是 2026-11-11 补的：第一版只有「选对工具」这一层，结果 E4 判了 OK 但数字是错的
（问「上个月」，工具没按期间过滤，答的是全部金额）。**工具选对 ≠ 答案正确**，必须验数字。

用法：
    python scripts/eval_e2e.py                 # 跑全部 7 题
    python scripts/eval_e2e.py --ids E1,E4     # 只跑部分
    python scripts/eval_e2e.py --allow-mock    # 仅自测脚本（明确打印警告）
退出码：0 = 全部通过；1 = 有断言失败或环境不满足。
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "scripts" / "eval" / "questions.jsonl"
LAST_RUN = ROOT / "scripts" / "eval" / "last_e2e.json"

ERP = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
MOCK_MARKERS = ("模拟模式",)


def post(url: str, payload: dict, headers: dict | None = None, timeout: int = 60):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    return urllib.request.urlopen(req, timeout=timeout)


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8", "ignore"))


def login() -> str:
    resp = post(f"{ERP}/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }, {"clientid": CLIENT_ID})
    return json.loads(resp.read().decode())["data"]["access_token"]


# ---------------------------------------------------------------- 真值（独立于被测工具）

def _db():
    """直接连 MySQL 算真值：如果也走 ERP 接口/工具，工具算错时断言会跟着一起错。"""
    for path in (str(ROOT / "assistant" / "libs"), str(ROOT / "assistant")):
        if path not in sys.path:
            sys.path.insert(0, path)
    from app import db  # noqa: PLC0415

    return db


def expected_truth(spec: dict) -> dict | None:
    """按题目声明的 expect_kpi 从库内独立算真值。"""
    try:
        db = _db()
    except Exception as exc:  # noqa: BLE001
        print(f"[真值] 无法连接数据库，数字断言将跳过：{exc}")
        return None

    metric = spec.get("metric")
    try:
        if metric == "purchase_amount":
            period = spec.get("period") or ""
            if period in ("prev_month", "this_month"):
                # 注意：db.query 会对 SQL 做 % 格式化，SQL 里写 date_format(...,'%Y-%m')
                # 会被当成占位符报 "not enough arguments for format string"，
                # 所以期间直接在 Python 里算，不塞进 SQL。
                today = datetime.date.today()
                year, month = today.year, today.month
                if period == "prev_month":
                    year, month = (year - 1, 12) if month == 1 else (year, month - 1)
                period = f"{year:04d}-{month:02d}"
            sql = "select coalesce(sum(amount_base),0) s, count(*) n from po_order where status='1' and del_flag='0'"
            params: tuple = ()
            if period:
                sql += " and order_date >= %s and order_date < date_add(%s, interval 1 month)"
                params = (period + "-01", period + "-01")
            row = db.query(sql, params)[0]
            return {"metric": metric, "period": period,
                    "value": float(row["s"]), "orders": int(row["n"])}

        if metric == "overdue_orders":
            rows = db.query("select order_no from po_order where status='1' "
                            "and expect_date is not null and expect_date < curdate()")
            return {"metric": metric, "count": len(rows),
                    "orderNos": [r["order_no"] for r in rows]}

        if metric == "order_count":
            status = str(spec.get("status", ""))
            row = db.query("select count(*) c from po_order where status=%s", (status,))[0]
            return {"metric": metric, "status": status, "count": int(row["c"])}

        if metric == "supplier_payment_days":
            row = db.query("select payment_days from md_supplier where id=%s",
                           (int(spec["supplier_id"]),))
            return {"metric": metric, "value": float(row[0]["payment_days"])} if row else None

        if metric == "stock_qty":
            row = db.query("select coalesce(sum(qty),0) q, coalesce(sum(locked_qty),0) l "
                           "from inv_stock where item_id=%s", (int(spec["item_id"]),))[0]
            qty = float(row["q"])
            locked = float(row["l"])
            # 用户问「还有多少库存」，账面和可用（账面−锁定）都算对；
            # 只报锁定量、或把多仓明细里某一行当合计，才算错。
            return {"metric": metric, "value": qty, "available": qty - locked}
    except Exception as exc:  # noqa: BLE001
        print(f"[真值] 计算失败（{spec}）：{exc}")
        return None
    print(f"[真值] 不认识的 expect_kpi.metric={metric}，数字断言将跳过")
    return None


def num_variants(value: float) -> list[str]:
    """模型可能写成 17860 / 17860.00 / 17,860.00 / 1.79万，都算对。"""
    out: list[str] = []
    for x in (value, round(value)):
        for fmt in ("{:g}", "{:.2f}", "{:,.0f}", "{:,.2f}"):
            s = fmt.format(x)
            if s not in out:
                out.append(s)
    if abs(value) >= 10000:
        for fmt in ("{:g}万", "{:.2f}万"):
            s = fmt.format(value / 10000)
            if s not in out:
                out.append(s)
    return out


def num_hit(text: str, variants: list[str]) -> bool:
    """数字命中判定：必须**独立成数**，不能是更长数字的一部分。

    为什么不用 `str(n) in reply`：真值 4 单时，回答「账期 45 天」「共 47 张单」
    里都含字符 `4`，子串判断会**误判为命中**——这正是「看着精确、其实没查对」的假绿来源。
    改成前后都不能紧邻数字/小数点/千分位逗号，才允许算命中；
    同时仍容忍 `18590` / `18,590.00` / `1.86万` 这类写法差异（见 num_variants）。
    """
    for v in variants:
        # 「1.86 万元」这种数字与单位之间有空格（甚至换行）的写法也要算命中
        tail = r"\s*万" if v.endswith("万") else ""
        head = v[:-1] if tail else v
        if re.search(r"(?<![\d.,])" + re.escape(head) + tail + r"(?!\d)", text):
            return True
    return False


def run_one(base: str, question: str, session: str, token: str, timeout: int) -> dict:
    """跑一次流式对话，返回 {events, blocks, trace, reply, auditId, error}。"""
    out = {"events": 0, "blocks": 0, "trace": {}, "reply": "", "auditId": None, "error": None}
    try:
        resp = post(f"{base}/chat/stream", {
            "sessionId": session, "question": question, "token": token,
        }, timeout=timeout)
    except urllib.error.HTTPError as exc:
        out["error"] = f"HTTP {exc.code}: {exc.read().decode('utf-8', 'ignore')[:200]}"
        return out
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"请求失败：{exc}"
        return out

    for raw in resp:
        line = raw.decode("utf-8", "ignore").strip()
        if not line.startswith("data:"):
            continue
        out["events"] += 1
        try:
            ev = json.loads(line[5:].strip())
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "done":
            out["blocks"] = len(ev.get("blocks") or [])
            out["trace"] = ev.get("trace") or {}
            out["reply"] = ev.get("reply") or ""
            out["auditId"] = ev.get("auditId")
        elif ev.get("type") == "error":
            out["error"] = ev.get("message") or "服务端返回 error 事件"
    return out


def judge(item: dict, got: dict, allow_mock: bool, truth: dict | None = None) -> list[str]:
    fails: list[str] = []
    if got["error"]:
        return [f"调用失败：{got['error']}"]

    trace = got["trace"] or {}
    if not allow_mock and trace.get("mock"):
        fails.append("走了 mock 模式（trace.mock=true），分数不可信")

    used = [t.get("name") for t in (trace.get("tools") or [])]

    # expect_tools：必须全部命中（严格）
    missing = [t for t in item.get("expect_tools") or [] if t not in used]
    if missing:
        fails.append(f"工具选择缺失 {missing}（实际调用 {used or '无'}）")

    # expect_tools_any：命中任一即可（同一意图有多种合理路径，如列表/明细、指标/明细）
    any_of = item.get("expect_tools_any") or []
    if any_of and not any(t in used for t in any_of):
        fails.append(f"工具选择未命中任一 {any_of}（实际调用 {used or '无'}）")

    # forbid_tools：明确禁止（如未给汇率时不得建草稿，验证汇率设防在模型侧真的生效）
    forbidden = [t for t in item.get("forbid_tools") or [] if t in used]
    if forbidden:
        fails.append(f"不该调用的工具被调用：{forbidden}")

    errored = [f"{t.get('name')}:{t.get('args')}" for t in (trace.get("tools") or [])
               if t.get("status") == "error"]
    if errored:
        fails.append(f"工具执行报错 {errored}")

    reply = (got["reply"] or "").strip()
    if len(reply) < 8:
        fails.append(f"回答过短或为空（{len(reply)} 字）")
    if any(m in reply for m in MOCK_MARKERS) and not allow_mock:
        fails.append("回答里出现「模拟模式」话术")

    expects = item.get("expect_answer_any") or []
    if expects and reply and not any(k in reply for k in expects):
        fails.append(f"回答未命中任一预期关键词 {expects}")

    # ---- 数字真值断言：工具选对不等于答案正确 ----
    spec = item.get("expect_kpi")
    if spec:
        if truth is None:
            fails.append("无法取得库内真值，数字断言未执行（不能当作通过）")
        elif truth.get("metric") == "overdue_orders":
            count = int(truth["count"])
            if not num_hit(reply, [str(count)]):
                fails.append(f"回答未出现真值单数 {count}（库内实测，须独立成数）")
            nos = truth.get("orderNos") or []
            if nos and not any(n in reply for n in nos):
                fails.append(f"回答没有点名任何真实逾期单号，无法证明查过库（真值示例 {nos[:3]}）")
        elif "count" in truth:
            if not num_hit(reply, [str(truth["count"])]):
                fails.append(f"回答数量与库内真值不符：应为 {truth['count']}"
                             f"（order_count status={truth.get('status')}）")
        elif "value" in truth:
            # 有的指标有多个正确口径（库存：账面 / 可用），任一命中即算对
            variants = num_variants(float(truth["value"]))
            if "available" in truth:
                variants += [v for v in num_variants(float(truth["available"])) if v not in variants]
            if not num_hit(reply, variants):
                extra = f"（或可用 {truth['available']}）" if "available" in truth else ""
                fails.append(f"回答数字与库内真值不符：应含 {variants[:5]} 之一"
                             f"（真值 {truth['value']}{extra}）")
    return fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000", help="助理服务地址")
    ap.add_argument("--ids", default="", help="只跑指定题号，逗号分隔，如 E1,E4")
    ap.add_argument("--timeout", type=int, default=180, help="单题超时秒数")
    ap.add_argument("--allow-mock", action="store_true", help="允许 mock 模式（仅自测脚本）")
    ap.add_argument("--truth-only", action="store_true",
                    help="只算并打印各题真值（不调 LLM、不需要 Key），用于校验判分基准")
    args = ap.parse_args()

    # ---------- 0. 环境闸门 ----------
    try:
        health = get_json(f"{args.base}/health")
    except Exception as exc:  # noqa: BLE001
        print(f"[环境] 助理服务不可达 {args.base}/health：{exc}")
        return 1
    llm = (health.get("llm") or "").strip()
    print(f"[环境] health: llm={llm} db={health.get('db')} erp={health.get('erp')}")
    if not llm.startswith("deepseek") and not args.allow_mock and not args.truth_only:
        print("[环境] 服务端未配置 DEEPSEEK_API_KEY（llm=mock）。"
              "真实联调必须先注入 Key 再启动，否则跑出来的分数是假的。")
        return 1
    if args.allow_mock:
        print("[警告] --allow-mock 已开启：本结果只能验证脚本逻辑，不能作为联调数据。")

    items = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    items = [i for i in items if i.get("kind") == "tool"]
    if args.ids:
        wanted = {x.strip().upper() for x in args.ids.split(",") if x.strip()}
        items = [i for i in items if i["id"].upper() in wanted]
    if not items:
        print("[环境] 没有匹配的题目")
        return 1

    if args.truth_only:
        print("[真值] 只算真值，不调用模型（不需要 Key）\n")
        bad = 0
        for item in items:
            spec_kpi = item.get("expect_kpi")
            if not spec_kpi:
                print(f"{item['id']:<3}（无 expect_kpi，不做数字断言）")
                continue
            truth = expected_truth(spec_kpi)
            if truth is None:
                bad += 1
                print(f"{item['id']:<3}FAIL  真值算不出来：{spec_kpi}")
                continue
            brief = {k: v for k, v in truth.items() if k != "orderNos"}
            nos = truth.get("orderNos")
            print(f"{item['id']:<3}OK    {brief}" + (f" 单号示例={nos[:3]}" if nos else ""))
        print(f"\n共 {len(items)} 题，真值不可用 {bad} 题")
        return 0 if bad == 0 else 1

    token = login()
    print(f"[环境] 登录成功，待测 {len(items)} 题\n")

    results: list[dict] = []
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for item in items:
        began = time.time()
        truth = expected_truth(item["expect_kpi"]) if item.get("expect_kpi") else None
        got = run_one(args.base, item["question"], f"e2e-{item['id']}-{stamp}", token, args.timeout)
        fails = judge(item, got, args.allow_mock, truth)
        trace = got["trace"] or {}
        used = [t.get("name") for t in (trace.get("tools") or [])]
        row = {
            "id": item["id"],
            "question": item["question"],
            "expectTools": item.get("expect_tools"),
            "usedTools": used,
            "truth": truth,
            "reply": (got["reply"] or "")[:400],
            "mock": bool(trace.get("mock")),
            "latencyMs": trace.get("latencyMs"),
            "tokenIn": trace.get("promptTokens"),
            "tokenOut": trace.get("completionTokens"),
            "blocks": got["blocks"],
            "auditId": got["auditId"],
            "ok": not fails,
            "fails": fails,
            "wallMs": int((time.time() - began) * 1000),
        }
        results.append(row)
        mark = "OK  " if row["ok"] else "FAIL"
        print(f"{row['id']:<3}{mark} 工具={'/'.join(used) or '无':<28} "
              f"{row['latencyMs'] or 0:>6}ms in/out={row['tokenIn']}/{row['tokenOut']}")
        if truth:
            print(f"      真值：{ {k: v for k, v in truth.items() if k != 'orderNos'} }")
        for f in fails:
            print(f"      - {f}")
        if row["reply"]:
            print(f"      答：{row['reply'][:70].replace(chr(10), ' ')}")

    ok = sum(1 for r in results if r["ok"])
    sel_ok = sum(1 for r in results if not any(f.startswith("工具选择") for f in r["fails"]))
    with_truth = [r for r in results if r.get("truth")]
    num_ok = sum(1 for r in with_truth
                 if not any("真值" in f or "不符" in f or "未出现" in f or "没有点名" in f
                            for f in r["fails"]))
    lat = [r["latencyMs"] for r in results if r["latencyMs"]]
    tin = sum(r["tokenIn"] or 0 for r in results)
    tout = sum(r["tokenOut"] or 0 for r in results)
    print("\n----- 汇总 -----")
    print(f"全部通过 {ok}/{len(results)}")
    print(f"  工具选择正确 {sel_ok}/{len(results)}")
    if with_truth:
        print(f"  答案数字正确 {num_ok}/{len(with_truth)}（真值由 MySQL 独立算出，不经被测工具）")
    if lat:
        print(f"端到端延迟：平均 {sum(lat) // len(lat)}ms / 最慢 {max(lat)}ms")
    print(f"token 消耗：输入 {tin} / 输出 {tout}")
    print(f"模式：{'mock（不可作为联调结论）' if any(r['mock'] for r in results) else '真实 DeepSeek'}")

    LAST_RUN.parent.mkdir(parents=True, exist_ok=True)
    LAST_RUN.write_text(json.dumps({
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "base": args.base,
        "mock": any(r["mock"] for r in results),
        "passed": ok,
        "total": len(results),
        "toolSelectionPassed": sel_ok,
        "numberTruthPassed": num_ok,
        "numberTruthTotal": len(with_truth),
        "tokenIn": tin,
        "tokenOut": tout,
        "results": results,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"明细：{LAST_RUN.relative_to(ROOT)}")

    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
