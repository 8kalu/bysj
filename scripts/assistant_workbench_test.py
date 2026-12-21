# -*- coding: utf-8 -*-
"""M3-01 工作台闭环验收（真实 ERP + 助理多实例 + Redis/DB 交叉验证）。

覆盖 AC-1~13：
  - 草稿 Redis 持久化、TTL、消费即删、跨进程（新实例 8002）确认不丢
  - 跨用户确认 403、坏 Redis 实例（8003）fail-closed
  - /chat/stream 首帧 meta 带 runId、/chat/cancel 真中断、cancelled 事件、审计与幂等
  - 取消鉴权（伪造 401 / 他人 403 / 本人 200）、正常流不受影响
  - 待办沿用 /erp/dashboard/summary（不新增 todos 端点）、真实 dist/ 已更新
  - --with-regression 追加 13 组 ERP 回归 + 4 个助理脚本

前置：
  MySQL 3306 / 后端 8080 / 助理 8000（ENABLE_DEBUG_TOOLS=1）/ Redis 6379（密码 ruoyi123）
  **助理 8001（不带 ENABLE_DEBUG_TOOLS，供 guard 的 AC-13「默认关闭返回 404」对照）**——
  缺 8001 时 guard 子脚本会以 status=-1 报 FAIL，看起来像代码坏了，实际是对照实例没起
  本脚本会自起 8002（正常 Redis）与 8003（REDIS_PORT=6399 坏 Redis），结束时回收。
运行（必须项目 Python 3.12）：
  python scripts/assistant_workbench_test.py
  python scripts/assistant_workbench_test.py --with-regression
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "assistant"))
sys.path.insert(0, str(ROOT / "assistant" / "libs"))

import pymysql  # noqa: E402
from app import draft_store  # noqa: E402

ERP = "http://127.0.0.1:8080"
AGENT = "http://127.0.0.1:8000"
AGENT_NEW = "http://127.0.0.1:8002"
AGENT_BAD = "http://127.0.0.1:8003"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

RESULTS: list[tuple[str, bool, str]] = []
ORDER_IDS: list[int] = []
DRAFT_TOKENS: list[str] = []
SESSIONS: list[str] = []
PROCS: list[subprocess.Popen] = []


# ---------------------------------------------------------------- 基础工具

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
        with OPENER.open(req, timeout=90) as r:
            raw = r.read().decode()
            try:
                return r.status, dict(r.headers.items()), json.loads(raw or "{}")
            except Exception:  # noqa: BLE001
                return r.status, dict(r.headers.items()), {"_raw": raw[:200]}
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, dict(e.headers.items()), json.loads(raw)
        except Exception:  # noqa: BLE001
            return e.code, dict(e.headers.items()), {"detail": raw[:300]}
    except Exception as e:  # noqa: BLE001
        return -1, {}, {"detail": str(e)}


def erp(method: str, path: str, body=None, token: str = ""):
    return call(ERP, method, path, body, {"Authorization": f"Bearer {token}"} if token else None)


def agent_call(base: str, path: str, body):
    return call(base, "POST", path, body)


def login(name: str, password: str) -> str:
    s, _, b = erp("POST", "/auth/login", {
        "clientId": CID, "grantType": "password", "username": name, "password": password,
    })
    assert s == 200 and b.get("code") == 200, (name, s, b)
    return b["data"]["access_token"]


def forged(token: str) -> str:
    h, p, s = token.split(".")
    return f"{h}.{p}.{s[:-1]}{'A' if s[-1] != 'A' else 'B'}"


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


def sql_exec(sql: str, args=()) -> int:
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            n = cur.rowcount
        conn.commit()
        return n
    finally:
        conn.close()


# ---------------------------------------------------------------- 子进程

def spawn_agent(port: int, extra_env: dict | None = None) -> bool:
    env = os.environ.copy()
    for k in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "ALL_PROXY", "all_proxy",
              "ENABLE_DEBUG_TOOLS"):
        env.pop(k, None)
    env["PYTHONPATH"] = f"{ROOT / 'assistant' / 'libs'};{ROOT / 'assistant'}"
    env.update(extra_env or {})
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT / "assistant"), env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    PROCS.append(proc)
    # 8003 的 /health 会同步探测坏 Redis（约 1s），timeout 必须大于它
    for _ in range(60):
        try:
            with OPENER.open(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.3)
    return False


def stop_procs() -> None:
    for proc in PROCS:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------- SSE

def sse_run(body: dict, on_event=None, timeout: int = 90) -> list[dict]:
    """逐帧读取 SSE；on_event 在每帧解析后同步调用（用于读到 meta 立刻取消）。"""
    req = urllib.request.Request(
        AGENT + "/chat/stream", data=json.dumps(body, ensure_ascii=False).encode(),
        method="POST", headers={"Content-Type": "application/json", "clientid": CID})
    events: list[dict] = []
    with OPENER.open(req, timeout=timeout) as r:
        buf = ""
        while True:
            line = r.readline()
            if not line:
                break
            text = line.decode("utf-8", "ignore")
            if text in ("\n", "\r\n"):
                if buf.startswith("data:"):
                    try:
                        ev = json.loads(buf[5:].strip())
                    except ValueError:
                        ev = None
                    if ev is not None:
                        events.append(ev)
                        if on_event:
                            on_event(ev)
                buf = ""
            else:
                buf += text
    return events


def poll_audit(session: str, seconds: float = 5.0):
    deadline = time.time() + seconds
    while time.time() < deadline:
        rows = sql_all(
            "select intent, answer from ai_audit_log where session_id=%s order by id desc limit 1",
            (session,))
        if rows:
            return rows[0]
        time.sleep(0.2)
    return None


# ---------------------------------------------------------------- 夹具

SUPPLIER = 0
ITEM = 0
CURRENCY = "CNY"
RATE = 1.0


def pick_fixtures() -> None:
    global SUPPLIER, ITEM, CURRENCY, RATE
    rows = sql_all("select id, currency from md_supplier order by id limit 1")
    assert rows, "md_supplier 为空"
    SUPPLIER, CURRENCY = int(rows[0][0]), (rows[0][1] or "CNY")
    RATE = 1.0 if CURRENCY == "CNY" else 7.12
    items = sql_all("select id from md_item order by id limit 1")
    assert items, "md_item 为空"
    ITEM = int(items[0][0])


def new_draft(admin: str):
    args = {"supplier_id": SUPPLIER, "items": [{"item_id": ITEM, "qty": 2, "price": 3.5}],
            "exchange_rate": RATE}
    s, _, b = agent_call(AGENT, "/debug/tool/create_po_draft", {"token": admin, "args": args})
    token = ((b.get("result") or {}) if b.get("ok") else {}).get("token")
    if token:
        DRAFT_TOKENS.append(token)
    return token, s, b


# ---------------------------------------------------------------- AC

def ac_redis_draft(admin: str) -> None:
    token, s, b = new_draft(admin)
    check("AC-1 草稿写入 Redis", bool(token) and draft_store.get(token) is not None,
          f"http={s} token={(token or '')[:8]}")
    if not token:
        print("      " + str(b)[:300])
        return
    ttl = draft_store.ttl(token)
    check("AC-1 TTL 在 (0,900]", 0 < ttl <= 900, f"ttl={ttl}")

    # 8002 是空内存新进程，能确认成功即证明「重启不丢」
    s2, _, b2 = agent_call(AGENT_NEW, "/draft/confirm", {"token": admin, "draftToken": token})
    order_id = b2.get("orderId")
    ok = s2 == 200 and bool(order_id)
    check("AC-2 新进程（8002）确认成功", ok, f"http={s2} orderId={order_id} {str(b2)[:120] if not ok else ''}")
    if ok:
        ORDER_IDS.append(int(order_id))
        row = sql_all("select id, supplier_id, currency, exchange_rate from po_order where id=%s",
                      (order_id,))
        check("AC-2 落库供应商/币种正确", bool(row) and int(row[0][1]) == SUPPLIER
              and str(row[0][2]) == CURRENCY, str(row))

    check("AC-3 确认后 Redis 键删除", draft_store.get(token) is None)
    s3, _, b3 = agent_call(AGENT, "/draft/confirm", {"token": admin, "draftToken": token})
    check("AC-3 二次确认返回原订单", s3 == 200 and b3.get("orderId") == order_id, f"http={s3}")


def ac_cross_user(admin: str, test: str) -> None:
    token, _, _ = new_draft(admin)
    if not token:
        check("AC-4 跨用户确认 403", False, "草稿未生成")
        return
    s, _, b = agent_call(AGENT, "/draft/confirm", {"token": test, "draftToken": token})
    check("AC-4 跨用户确认 403", s == 403, f"http={s} {str(b)[:100]}")
    check("AC-4 跨用户未消费草稿", draft_store.get(token) is not None)
    s2, _, b2 = agent_call(AGENT, "/draft/confirm", {"token": admin, "draftToken": token})
    ok = s2 == 200 and b2.get("orderId")
    check("AC-4 本人随后可确认", bool(ok), f"http={s2}")
    if ok:
        ORDER_IDS.append(int(b2["orderId"]))


def ac_fail_closed(admin: str) -> None:
    s, _, b = call(AGENT_BAD, "GET", "/health")
    check("AC-5 坏 Redis 实例 draftStore=error", s == 200 and b.get("draftStore") == "error",
          f"http={s} draftStore={b.get('draftStore')}")
    s2, _, b2 = agent_call(AGENT_BAD, "/debug/tool/create_po_draft", {
        "token": admin,
        "args": {"supplier_id": SUPPLIER,
                 "items": [{"item_id": ITEM, "qty": 1, "price": 1}],
                 "exchange_rate": RATE}})
    err = str(b2.get("error") or "")
    check("AC-5 Redis 不可用时不静默成功", b2.get("ok") is False and "草稿存储不可用" in err,
          f"ok={b2.get('ok')} err={err[:60]}")
    s3, _, b3 = agent_call(AGENT_BAD, "/draft/confirm", {"token": admin, "draftToken": "no-such-token"})
    check("AC-5 坏 Redis 确认返回 503", s3 == 503, f"http={s3} {str(b3)[:80]}")


def ac_stream_cancel(admin: str) -> None:
    session = f"m301-cancel-{int(time.time() * 1000)}"
    SESSIONS.append(session)
    holder: dict = {}

    def on_event(ev: dict) -> None:
        if ev.get("type") == "meta" and "cancel" not in holder:
            holder["cancel"] = agent_call(AGENT, "/chat/cancel",
                                          {"token": admin, "runId": ev["runId"]})

    events = sse_run({"question": "逾期交货合同怎么约定的？", "token": admin,
                      "sessionId": session, "stepDelayMs": 4000}, on_event)
    types = [e.get("type") for e in events]
    check("AC-6 首帧 meta 且带 runId",
          bool(types) and types[0] == "meta" and bool(events[0].get("runId")), str(types[:3]))
    status, _, body = holder.get("cancel", (-1, {}, {}))
    check("AC-7 取消返回 cancelling",
          status == 200 and (body or {}).get("status") == "cancelling",
          f"http={status} {str(body)[:100]}")
    check("AC-7 收到 cancelled 事件", "cancelled" in types, str(types))
    check("AC-7 无 done 事件", "done" not in types, str(types))

    row = poll_audit(session)
    check("AC-8 取消审计 intent=cancelled", bool(row) and row[0] == "cancelled", str(row))
    check("AC-8 取消不写 reply", bool(row) and not (row[1] or ""), str(row))

    run_id = events[0].get("runId") if events else ""
    s2, _, b2 = agent_call(AGENT, "/chat/cancel", {"token": admin, "runId": run_id})
    check("AC-8 重复取消幂等", s2 == 200 and b2.get("status") == "finished", f"http={s2} {b2}")


def ac_cancel_auth(admin: str, test: str) -> None:
    session = f"m301-auth-{int(time.time() * 1000)}"
    SESSIONS.append(session)
    holder: dict = {}

    def on_event(ev: dict) -> None:
        if ev.get("type") == "meta" and "done" not in holder:
            rid = ev["runId"]
            holder["done"] = True
            holder["forged"] = agent_call(AGENT, "/chat/cancel",
                                          {"token": forged(admin), "runId": rid})
            holder["other"] = agent_call(AGENT, "/chat/cancel", {"token": test, "runId": rid})
            holder["self"] = agent_call(AGENT, "/chat/cancel", {"token": admin, "runId": rid})

    events = sse_run({"question": "查一下逾期订单", "token": admin,
                      "sessionId": session, "stepDelayMs": 4000}, on_event)
    types = [e.get("type") for e in events]
    check("AC-9 伪造 token 取消 401", holder.get("forged", (-1,))[0] == 401,
          f"http={holder.get('forged', (-1,))[0]}")
    check("AC-9 他人 run 取消 403", holder.get("other", (-1,))[0] == 403,
          f"http={holder.get('other', (-1,))[0]} {str(holder.get('other', (0, 0, {}))[2])[:80]}")
    check("AC-9 本人取消 200", holder.get("self", (-1,))[0] == 200,
          f"http={holder.get('self', (-1,))[0]}")
    check("AC-9 最终仍被取消且无 done", "cancelled" in types and "done" not in types, str(types))


def ac_normal_stream(admin: str) -> None:
    session = f"m301-normal-{int(time.time() * 1000)}"
    SESSIONS.append(session)
    events = sse_run({"question": "逾期交货合同怎么约定的？", "token": admin, "sessionId": session})
    types = [e.get("type") for e in events]
    check("AC-10 正常流 meta→done", bool(types) and types[0] == "meta" and "done" in types,
          str(types))
    check("AC-10 正常流不出现 cancelled", "cancelled" not in types, str(types))
    row = poll_audit(session)
    check("AC-10 正常审计非 cancelled", bool(row) and row[0] != "cancelled", str(row))


def ac_dist_and_todos(admin: str) -> None:
    dist = ROOT / "vendor" / "plus-ui" / "dist"
    assets = list((dist / "assets").glob("*.js")) if (dist / "assets").exists() else []
    hit = any("停止生成" in p.read_text(encoding="utf-8", errors="ignore") for p in assets)
    check("AC-11 dist 产物含「停止生成」", hit, f"{len(assets)} 个 js")
    check("AC-11 dist 备份存在", (ROOT / "vendor" / "plus-ui" / "dist-backup-20261111").exists())

    s, _, b = erp("GET", "/erp/dashboard/summary", token=admin)
    data = b.get("data") or {}
    need = {"overdueReceiptLines", "poStatus", "receiptDraft"}
    check("AC-12 summary 字段齐全", s == 200 and need <= set(data),
          f"http={s} keys={sorted(data)[:8]}")
    s2, _, b2 = erp("GET", "/erp/workbench/todos", token=admin)
    check("AC-12 未新增 todos 端点（避免重复开发）",
          s2 == 404 or b2.get("code") == 404, f"http={s2} code={b2.get('code')}")
    vue = (ROOT / "vendor" / "plus-ui" / "src" / "views" / "erp" / "workbench" / "index.vue"
           ).read_text(encoding="utf-8")
    check("AC-12 前端 computed 字段与 summary 一致", all(k in vue for k in need))


def run_script(name: str) -> bool:
    env = os.environ.copy()
    for k in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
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


def ac_scripts(with_regression: bool) -> None:
    for name in ("assistant_smoke_test.py", "assistant_draft_test.py",
                 "assistant_tool_contract_test.py",
                 "assistant_sse_test.py", "assistant_guard_test.py"):
        run_script(name)
    if with_regression:
        print("\n=== 13 组既有回归 ===")
        for name in (
            "erp_currency_check.py", "erp_e2e_test.py", "erp_so_test.py", "erp_shipment_test.py",
            "erp_reverse_test.py", "erp_concurrency_test.py", "erp_shipment_concurrency_test.py",
            "erp_permission_test.py", "erp_receipt_perm_test.py", "check_crud_api.py",
            "erp_statement_test.py", "erp_transfer_test.py", "erp_unordered_test.py",
        ):
            run_script(name)


# ---------------------------------------------------------------- 清理

def cleanup() -> None:
    for oid in ORDER_IDS:
        try:
            sql_exec("delete from po_order_item where order_id=%s", (oid,))
            sql_exec("delete from po_order where id=%s", (oid,))
        except Exception:  # noqa: BLE001
            pass
    for token in DRAFT_TOKENS:
        if token:
            try:
                draft_store.delete(token)
            except Exception:  # noqa: BLE001
                pass
    for session in SESSIONS:
        try:
            sql_exec("delete from ai_audit_log where session_id=%s", (session,))
        except Exception:  # noqa: BLE001
            pass
    stop_procs()
    print(f"[清理] 订单 {len(ORDER_IDS)} 张 / 草稿 {len(DRAFT_TOKENS)} 个 / 会话 {len(SESSIONS)} 条 / 子进程 {len(PROCS)} 个")


# ---------------------------------------------------------------- main

def main() -> int:
    with_regression = "--with-regression" in sys.argv
    print("=== M3-01 工作台闭环验收 ===")
    try:
        admin = login("admin", "admin123")
        test = login("test", "666666")
        pick_fixtures()
        check("前置：admin/test 登录 + 夹具就绪", True,
              f"supplier={SUPPLIER}({CURRENCY}) item={ITEM}")
    except Exception as e:  # noqa: BLE001
        print(f"[FAIL] 服务或数据未就绪：{e}")
        return 1

    try:
        check("前置：8002 正常实例启动", spawn_agent(8002))
        check("前置：8003 坏 Redis 实例启动", spawn_agent(8003, {
            "REDIS_PORT": "6399", "ENABLE_DEBUG_TOOLS": "1"}))

        ac_redis_draft(admin)
        ac_cross_user(admin, test)
        ac_fail_closed(admin)
        ac_stream_cancel(admin)
        ac_cancel_auth(admin, test)
        ac_normal_stream(admin)
        ac_dist_and_todos(admin)
        ac_scripts(with_regression)
    finally:
        cleanup()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(f"\n=== 汇总：{passed}/{total} 项 OK ===")
    for title, ok, detail in RESULTS:
        if not ok:
            print(f"  FAIL: {title}  {detail}")
    print("结论：" + ("工作台闭环验收通过" if passed == total else "存在失败项，见上方 FAIL"))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
