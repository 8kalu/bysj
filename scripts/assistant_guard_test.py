# -*- coding: utf-8 -*-
"""M2-06 助理侧设防验收（真实 ERP + 助理双实例 + DB 交叉验证）。

覆盖 AC-1~15：主数据精确性、双币汇率设防、JWT 验签、token 活跃、草稿/审计归属、
调试端点开关、CORS 白名单、既有助理脚本不破。

前置：
  MySQL 3306 / 后端 8080（含 M2-06 汇率校验的新 jar） /
  助理 8000（ENABLE_DEBUG_TOOLS=1）/ 助理 8001（默认关闭调试端点）
运行（必须用项目 Python 3.12，依赖是 cp312）：
  python scripts/assistant_guard_test.py
  python scripts/assistant_guard_test.py --with-regression   # 追加 13 组 ERP 回归
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "assistant" / "libs"))
import pymysql  # noqa: E402

ERP = "http://127.0.0.1:8080"
AGENT = "http://127.0.0.1:8000"
AGENT_CLOSED = "http://127.0.0.1:8001"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ASSISTANT_REMARK = "由智能助理生成（已人工确认）"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
STARTED_AT = datetime.now() - timedelta(seconds=3)

RESULTS: list[tuple[str, bool, str]] = []
CREATED_ORDER_IDS: list[int] = []


def check(title: str, passed: bool, detail: str = "") -> None:
    RESULTS.append((title, bool(passed), detail))
    print(f"[{'OK ' if passed else 'FAIL'}] {title}" + (f"  {detail}" if detail else ""))


def call(base: str, method: str, path: str, body=None, headers: dict | None = None):
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    hdr = {"Content-Type": "application/json", "clientid": CID}
    if headers:
        hdr.update(headers)
    req = urllib.request.Request(base + path, data=data, method=method, headers=hdr)
    try:
        with OPENER.open(req, timeout=60) as r:
            raw = r.read().decode()
            try:
                parsed = json.loads(raw or "{}")
            except Exception:  # noqa: BLE001
                # CORS 预检返回的是纯文本 "OK"，不是 JSON
                parsed = {"_raw": raw[:200]}
            return r.status, dict(r.headers.items()), parsed
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            parsed = json.loads(raw)
        except Exception:  # noqa: BLE001
            parsed = {"detail": raw[:300]}
        return e.code, dict(e.headers.items()), parsed
    except Exception as e:  # noqa: BLE001
        return -1, {}, {"detail": str(e)}


def header_get(headers: dict, key: str) -> str | None:
    lower = key.lower()
    for k, v in headers.items():
        if k.lower() == lower:
            return v
    return None


def erp(method: str, path: str, body=None, token: str = ""):
    hdr = {"Authorization": f"Bearer {token}"} if token else None
    return call(ERP, method, path, body, hdr)


def login(name: str, password: str) -> str:
    s, _, b = erp("POST", "/auth/login", {
        "clientId": CID, "grantType": "password",
        "username": name, "password": password,
    })
    assert s == 200 and b.get("code") == 200, (name, s, b)
    return b["data"]["access_token"]


def db():
    return pymysql.connect(host="127.0.0.1", port=3306, user="ruoyi", password="ruoyi123",
                           database="ry-erp", charset="utf8mb4")


def sql_all(sql: str, args=()) -> list[tuple]:
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return list(cur.fetchall())
    finally:
        conn.close()


def forged(token: str) -> str:
    """payload 合法、签名错误 —— 用来验证「只 base64 不验签」是否真的堵住了。"""
    h, p, s = token.split(".")
    return f"{h}.{p}.{s[:-1]}{'A' if s[-1] != 'A' else 'B'}"


def make_draft(token: str, supplier_id: int, items: list[dict], rate=None):
    args = {"supplier_id": supplier_id, "items": items}
    if rate is not None:
        args["exchange_rate"] = rate
    return call(AGENT, "POST", "/debug/tool/create_po_draft",
                {"token": token, "args": args})


def confirm(token: str, draft_token: str, rate=None):
    body: dict = {"token": token, "draftToken": draft_token}
    if rate is not None:
        body["exchangeRate"] = rate
    return call(AGENT, "POST", "/draft/confirm", body)


def order_row(order_id: int):
    rows = sql_all("""select id, order_no, supplier_id, currency, exchange_rate,
                             total_amount, amount_base, status, remark
                        from po_order where id=%s""", (order_id,))
    return rows[0] if rows else None


def cleanup() -> None:
    """删除本轮助理确认产生的草稿单（含中途崩溃遗留），草稿无库存流水，可安全删主子表。"""
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select id from po_order where remark=%s and create_time>=%s",
                (ASSISTANT_REMARK, STARTED_AT.strftime("%Y-%m-%d %H:%M:%S")),
            )
            ids = [int(r[0]) for r in cur.fetchall()]
            for oid in ids:
                cur.execute("delete from po_order_item where order_id=%s", (oid,))
                cur.execute("delete from po_order where id=%s", (oid,))
        conn.commit()
        print(f"\n[清理] 本轮助理草稿单 {len(ids)} 张已删除（不影响历史数据）")
    finally:
        conn.close()


# ---------------------------------------------------------------- AC-1/3/6

def ac_draft_exact_match(admin: str) -> None:
    s, _, b = make_draft(admin, 3000002,
                         [{"item_id": 1000003, "qty": 3, "price": 2.5}], 7.12)
    d = (b.get("result") or {}) if isinstance(b, dict) else {}
    ok = (s == 200 and b.get("ok") is True and d.get("supplierId") == 3000002
          and d.get("currency") == "USD" and len(d.get("items") or []) == 1
          and d["items"][0]["itemId"] == 1000003)
    check("AC-1 草稿供应商/币种/物料精确匹配（不再取列表首行）", ok,
          f"supplierId={d.get('supplierId')} currency={d.get('currency')} itemId={d.get('items', [{}])[0].get('itemId')}")

    check("AC-6 外币草稿返回 lastRate 建议值", bool(d.get("lastRate")) and d["lastRate"] != 1,
          f"lastRate={d.get('lastRate')}")

    if not ok:
        check("AC-1 落库 DB 一致", False, "草稿未生成，跳过落库")
        check("AC-3 汇率 7.12 正确落库", False, "草稿未生成，跳过落库")
        return

    s2, _, c2 = confirm(admin, d["token"])
    oid = c2.get("orderId") if isinstance(c2, dict) else None
    check("AC-3 确认落库成功", s2 == 200 and bool(oid), f"status={s2} orderId={oid}")
    if not oid:
        check("AC-1 落库 DB 一致", False, "未落库")
        check("AC-3 汇率 7.12 正确落库", False, "未落库")
        return
    CREATED_ORDER_IDS.append(int(oid))
    row = order_row(int(oid))
    items = sql_all("select item_id, qty, price from po_order_item where order_id=%s", (int(oid),))
    db_ok = bool(row) and row[2] == 3000002 and str(row[3]).upper() == "USD" \
        and len(items) == 1 and int(items[0][0]) == 1000003
    check("AC-1 落库 DB 一致", db_ok,
          f"supplier_id={row[2] if row else '-'} currency={row[3] if row else '-'} item_id={items[0][0] if items else '-'}")

    rate_ok = bool(row) and abs(float(row[4]) - 7.12) < 0.0001 \
        and abs(float(row[6]) - round(7.5 * 7.12, 4)) < 0.01
    check("AC-3 汇率 7.12 落库且 amount_base=原币×汇率", rate_ok,
          f"rate={row[4] if row else '-'} amount_base={row[6] if row else '-'} 期望={round(7.5*7.12,4)}")


# ---------------------------------------------------------------- AC-2/5

def ac_rate_required(admin: str) -> None:
    s, _, b = make_draft(admin, 3000002, [{"item_id": 1000003, "qty": 1, "price": 2}])
    err = (b.get("error") or "") if isinstance(b, dict) else ""
    check("AC-2 助理侧外币缺汇率被拒且不生成草稿",
          b.get("ok") is False and "汇率" in err and not (b.get("result") or {}).get("token"),
          err[:90])

    base_payload = {
        "supplierId": 3000002, "orderDate": "2026-11-11",
        "currency": "USD", "remark": "M2-06验收-外币缺汇率",
        "items": [{"itemId": 1000003, "qty": 1, "price": 2}],
    }
    before = sql_all("select count(*) from po_order")[0][0]
    s, _, r = erp("POST", "/erp/po", base_payload, admin)
    after = sql_all("select count(*) from po_order")[0][0]
    check("AC-2 后端外币缺汇率被拒且零落库", r.get("code") != 200 and before == after,
          f"code={r.get('code')} msg={str(r.get('msg'))[:70]} 订单数 {before}→{after}")

    for label, value in (("0", 0), ("-1", -1), ("1", 1)):
        p = dict(base_payload, exchangeRate=value)
        s, _, r = erp("POST", "/erp/po", p, admin)
        check(f"AC-5 后端拒绝非法汇率 {label}", r.get("code") != 200,
              f"code={r.get('code')} msg={str(r.get('msg'))[:60]}")

    for label, value in (("0", 0), ("1", 1)):
        s, _, b = make_draft(admin, 3000002, [{"item_id": 1000003, "qty": 1, "price": 2}], value)
        err = (b.get("error") or "") if isinstance(b, dict) else ""
        check(f"AC-5 助理拒绝非法汇率 {label}", b.get("ok") is False and "汇率" in err,
              err[:70])

    # 外币「不带 currency」时后端应取供应商档案币种（USD）并同样拒绝
    p = {k: v for k, v in base_payload.items() if k != "currency"}
    s, _, r = erp("POST", "/erp/po", p, admin)
    check("AC-2 币种缺省时按档案币种 USD 判定", r.get("code") != 200,
          f"code={r.get('code')} msg={str(r.get('msg'))[:60]}")

    # CNY + 1 必须仍然可用（保证 12 组既有回归不被新校验挡住）
    p = dict(base_payload, currency="CNY", exchangeRate=1)
    s, _, r = erp("POST", "/erp/po", p, admin)
    cny_ok = r.get("code") == 200
    if cny_ok:
        CREATED_ORDER_IDS.append(int(r["data"]))
    check("AC-4 CNY+1 路径未被新校验误伤", cny_ok, f"code={r.get('code')}")


# ---------------------------------------------------------------- AC-4/7

def ac_rate_override(admin: str) -> None:
    s, _, b = make_draft(admin, 3000001, [{"item_id": 1000001, "qty": 2, "price": 3}])
    d = (b.get("result") or {}) if isinstance(b, dict) else {}
    check("AC-4 CNY 供应商不传汇率自动为 1", b.get("ok") is True and d.get("exchangeRate") == 1,
          f"currency={d.get('currency')} rate={d.get('exchangeRate')}")
    if d.get("token"):
        s2, _, c2 = confirm(admin, d["token"])
        oid = c2.get("orderId") if isinstance(c2, dict) else None
        if oid:
            CREATED_ORDER_IDS.append(int(oid))
            row = order_row(int(oid))
            check("AC-4 CNY 落库 rate=1 且不判脏", bool(row) and abs(float(row[4]) - 1) < 0.0001,
                  f"rate={row[4] if row else '-'}")
        else:
            check("AC-4 CNY 落库 rate=1 且不判脏", False, str(c2)[:100])

    s, _, b = make_draft(admin, 3000002, [{"item_id": 1000003, "qty": 2, "price": 3}], 7.12)
    d = (b.get("result") or {}) if isinstance(b, dict) else {}
    if not d.get("token"):
        check("AC-7 确认前覆盖汇率", False, "草稿未生成")
        return
    s_bad, _, r_bad = confirm(admin, d["token"], 1)
    check("AC-7 非法覆盖被拒且草稿未被消费", s_bad == 400 and "汇率" in str(r_bad.get("detail", "")),
          f"status={s_bad} detail={str(r_bad.get('detail'))[:60]}")
    s_ok, _, r_ok = confirm(admin, d["token"], 7.25)
    oid = r_ok.get("orderId") if isinstance(r_ok, dict) else None
    check("AC-7 合法覆盖生效（人工改汇率后落库）", s_ok == 200 and bool(oid),
          f"status={s_ok} orderId={oid}")
    if oid:
        CREATED_ORDER_IDS.append(int(oid))
        row = order_row(int(oid))
        check("AC-7 落库按覆盖值 7.25 计算本位币",
              bool(row) and abs(float(row[4]) - 7.25) < 0.0001
              and abs(float(row[6]) - round(6 * 7.25, 4)) < 0.01,
              f"rate={row[4] if row else '-'} amount_base={row[6] if row else '-'}")


# ---------------------------------------------------------------- AC-9/10/11/12

def ac_security(admin: str, test: str) -> None:
    bad = forged(admin)
    paths = [
        ("POST", "/chat", {"question": "测试", "token": bad}),
        ("POST", "/draft/confirm", {"token": bad, "draftToken": "not-exist"}),
        ("GET", "/audit/ac-guard", None),
    ]
    for method, path, body in paths:
        s, _, _ = call(AGENT, method, path, body, {"Authorization": f"Bearer {bad}"})
        check(f"AC-9 伪造签名 token 被拒 {method} {path.split('?')[0]}", s == 401, f"status={s}")
    s, _, _ = call(AGENT, "POST", "/debug/tool/search_docs",
                   {"token": bad, "args": {"query": "采购"}})
    check("AC-9 伪造签名 token 被拒 POST /debug/tool", s == 401, f"status={s}")

    # 合法签名但已在 ERP 退出登录（该 token 从未被助理缓存过）
    fresh = login("admin", "admin123")
    s, _, out = erp("POST", "/auth/logout", {}, fresh)
    s2, _, _ = call(AGENT, "POST", "/chat", {"question": "测试", "token": fresh})
    check("AC-10 已退出登录的合法签名 token 被拒", s2 == 401,
          f"logout={out.get('code')} chat={s2}")

    # 草稿归属：admin 建草稿，test 确认应 403 且不消费
    s, _, b = make_draft(admin, 3000002, [{"item_id": 1000003, "qty": 1, "price": 5}], 7.12)
    d = (b.get("result") or {}) if isinstance(b, dict) else {}
    if not d.get("token"):
        check("AC-11 跨用户确认被拒", False, "草稿未生成")
    else:
        s_bad, _, _ = confirm(test, d["token"])
        s_ok, _, r_ok = confirm(admin, d["token"])
        oid = r_ok.get("orderId") if isinstance(r_ok, dict) else None
        if oid:
            CREATED_ORDER_IDS.append(int(oid))
        check("AC-11 跨用户确认 403 且草稿未被消费", s_bad == 403 and s_ok == 200,
              f"test={s_bad} admin={s_ok}")

    # 审计归属
    session = f"ac-guard-admin-{int(datetime.now().timestamp())}"
    s, _, _ = call(AGENT, "POST", "/chat",
                   {"question": "采购制度怎么规定", "token": admin, "sessionId": session})
    check("AC-12 审计写入成功", s == 200, f"status={s}")
    s_b, _, r_b = call(AGENT, "GET", f"/audit/{session}", headers={"Authorization": f"Bearer {test}"})
    s_a, _, r_a = call(AGENT, "GET", f"/audit/{session}", headers={"Authorization": f"Bearer {admin}"})
    check("AC-12 他人查审计返回 0 行、本人可见", s_b == 200 and not r_b.get("rows")
          and s_a == 200 and bool(r_a.get("rows")),
          f"test rows={len(r_b.get('rows') or [])} admin rows={len(r_a.get('rows') or [])}")

    # admin 例外：可查别人的 session
    session_t = f"ac-guard-test-{int(datetime.now().timestamp())}"
    s, _, _ = call(AGENT, "POST", "/chat",
                   {"question": "采购制度怎么规定", "token": test, "sessionId": session_t})
    s_a2, _, r_a2 = call(AGENT, "GET", f"/audit/{session_t}", headers={"Authorization": f"Bearer {admin}"})
    check("AC-12 admin 可查他人会话（排查例外）", s == 200 and s_a2 == 200 and bool(r_a2.get("rows")),
          f"test chat={s} admin rows={len(r_a2.get('rows') or [])}")


# ---------------------------------------------------------------- AC-13/14

def ac_debug_and_cors(admin: str) -> None:
    body = {"token": admin, "args": {"query": "采购"}}
    s_off, _, _ = call(AGENT_CLOSED, "POST", "/debug/tool/search_docs", body)
    check("AC-13 调试端点默认关闭返回 404", s_off == 404, f"status={s_off}")
    s_bad, _, _ = call(AGENT, "POST", "/debug/tool/search_docs",
                       {"token": forged(admin), "args": {"query": "采购"}})
    s_ok, _, r_ok = call(AGENT, "POST", "/debug/tool/search_docs", body)
    check("AC-13 开启后仍需验签、合法 token 可用",
          s_bad == 401 and s_ok == 200 and r_ok.get("ok") is True,
          f"forged={s_bad} valid={s_ok}")

    evil = {"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"}
    s_e, h_e, _ = call(AGENT, "OPTIONS", "/chat", None, evil)
    allowed = {"Origin": "http://localhost:8081", "Access-Control-Request-Method": "POST"}
    s_a, h_a, _ = call(AGENT, "OPTIONS", "/chat", None, allowed)
    acao_bad = header_get(h_e, "Access-Control-Allow-Origin")
    acao_ok = header_get(h_a, "Access-Control-Allow-Origin")
    check("AC-14 白名单外 Origin 不放行", acao_bad is None, f"ACAO={acao_bad} status={s_e}")
    check("AC-14 白名单内 Origin 放行", acao_ok == "http://localhost:8081",
          f"ACAO={acao_ok} status={s_a}")


# ---------------------------------------------------------------- AC-8/15/16

def run_script(name: str, with_regression: bool = False) -> bool:
    env = dict(__import__("os").environ)
    for k in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "ALL_PROXY"):
        env.pop(k, None)
    env["PYTHONPATH"] = f"{ROOT / 'assistant' / 'libs'};{ROOT / 'assistant'}"
    try:
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / name)],
                           capture_output=True, text=True, timeout=300, env=env,
                           cwd=str(ROOT))
    except Exception as e:  # noqa: BLE001
        check(f"脚本 {name}", False, str(e)[:100])
        return False
    out = (p.stdout or "") + (p.stderr or "")
    bad = "[FAIL]" in out or "存在异常" in out or "存在问题" in out or "缺少预期事件" in out
    ok = p.returncode == 0 and not bad
    check(f"脚本 {name}", ok, f"exit={p.returncode} FAIL标记={bad}")
    if not ok:
        print("      " + out.strip().replace("\n", "\n      ")[-800:])
    return ok


def ac_scripts_and_guard(with_regression: bool) -> None:
    check("AC-8 双币守门（外币 rate=1 残留 0）", run_script("erp_currency_check.py"))
    for name in ("assistant_smoke_test.py", "assistant_draft_test.py", "assistant_sse_test.py"):
        run_script(name)
    if with_regression:
        print("\n=== 12 组既有回归（双币守门已在 AC-8 跑过，合计 13 组）===")
        for name in (
            "erp_e2e_test.py", "erp_so_test.py", "erp_shipment_test.py", "erp_reverse_test.py",
            "erp_concurrency_test.py", "erp_shipment_concurrency_test.py", "erp_permission_test.py",
            "erp_receipt_perm_test.py", "check_crud_api.py", "erp_statement_test.py",
            "erp_transfer_test.py", "erp_unordered_test.py",
        ):
            run_script(name)


# ---------------------------------------------------------------- main

def main() -> int:
    with_regression = "--with-regression" in sys.argv
    print("=== M2-06 助理侧设防验收 ===")
    try:
        admin = login("admin", "admin123")
        test = login("test", "666666")
        check("前置：admin / test 登录成功", True)
    except Exception as e:  # noqa: BLE001
        print(f"[FAIL] 服务未就绪：{e}")
        return 1

    try:
        ac_draft_exact_match(admin)
        ac_rate_required(admin)
        ac_rate_override(admin)
        ac_security(admin, test)
        ac_debug_and_cors(admin)
        ac_scripts_and_guard(with_regression)
    finally:
        cleanup()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(f"\n=== 汇总：{passed}/{total} 项 OK ===")
    for title, ok, detail in RESULTS:
        if not ok:
            print(f"  FAIL: {title}  {detail}")
    print("结论：" + ("助理侧设防验收通过" if passed == total else "存在失败项，见上方 FAIL"))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
