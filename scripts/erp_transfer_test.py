# -*- coding: utf-8 -*-
"""M2-05 库存调拨验收：AC-1~AC-10（真实 API + 数据库交叉验证 + 并发）。

覆盖：
  AC-1  草稿不动库存、同物料合并        #draft_no_stock_change
  AC-2  五类非法入参被拒且不落数据      #validation_reject
  AC-3  过账一进一出、两条流水          #post_two_legs
  AC-4  重复过账/红冲、草稿红冲被拒     #idempotent_guard
  AC-5  库存不足（含已锁定量）整体回滚  #insufficient_rollback
  AC-6  红冲两仓回退、两条反向流水      #reverse_restore
  AC-7  库存对账 = 0，流水与余额一致    #stock_reconcile
  AC-8  无权限 403                      #permission
  AC-9  导出合法 xlsx                   #export
  AC-10 并发不重复过账、不出现负库存    #concurrency
另验：列表筛选、锁定的可用量保护、/erp/stock/check。

前置：Redis + 后端 8080（新 jar）已启动，data/sql/erp_transfer_schema.sql 与
      erp_transfer_menu.sql 已执行。
运行：env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY -u ALL_PROXY \
        python scripts/erp_transfer_test.py

数据约定：本轮全部已过账单据都会红冲，使两仓库存回到脚本开始前；
          草稿单据在 finally 中删除，不留残余数据；有流水佐证的历史单据保留。
"""
from __future__ import annotations

import io
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

BASE = "http://127.0.0.1:8080"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000001
FROM_WH = 2000001
TO_WH = 2000002
USERS = {"admin": "admin123", "test": "666666"}
TODAY = date.today().strftime("%Y-%m-%d")

TOKEN = ""
TEST_TOKEN = ""
ok_all = True
DRAFT_IDS: list[int] = []
POSTED_NOS: list[str] = []


def call(method: str, path: str, body=None, token: str | None = None, timeout: int = 40):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CID}
    tk = token if token is not None else TOKEN
    if tk:
        headers["Authorization"] = "Bearer " + tk
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}
    except Exception as e:  # noqa: BLE001
        return {"code": -1, "msg": str(e)}


def login(name: str) -> str | None:
    r = call("POST", "/auth/login", {
        "clientId": CID, "grantType": "password",
        "username": name, "password": USERS[name],
    }, token="")
    return r["data"]["access_token"] if r.get("code") == 200 else None


def check(title: str, passed: bool, detail: str = "") -> None:
    global ok_all
    ok_all &= bool(passed)
    print(f"[{'OK ' if passed else 'FAIL'}] {title}" + (f"  {detail}" if detail else ""))


def db():
    sys.path.insert(0, "assistant/libs")
    import pymysql
    return pymysql.connect(host="127.0.0.1", port=3306, user="ruoyi",
                           password="ruoyi123", database="ry-erp", charset="utf8mb4",
                           autocommit=True)


def snapshot(item: int, whs: tuple[int, ...]) -> dict[tuple, tuple[Decimal, Decimal]]:
    conn = db()
    try:
        cur = conn.cursor()
        holders = ",".join(["%s"] * len(whs))
        cur.execute(f"""select item_id, warehouse_id, qty, locked_qty from inv_stock
                        where item_id = %s and warehouse_id in ({holders}) and batch_no = '-'""",
                    [item, *whs])
        return {(r[0], r[1]): (Decimal(str(r[2])), Decimal(str(r[3]))) for r in cur.fetchall()}
    finally:
        conn.close()


def logs_of(biz_no: str) -> list[tuple]:
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("""select biz_type, warehouse_id, change_qty, change_locked
                       from inv_stock_log where biz_no = %s order by id""", [biz_no])
        return [(r[0], r[1], Decimal(str(r[2])), Decimal(str(r[3]))) for r in cur.fetchall()]
    finally:
        conn.close()


def log_count() -> int:
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select count(*) from inv_stock_log")
        return int(cur.fetchone()[0])
    finally:
        conn.close()


def doc_count() -> int:
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select count(*) from inv_transfer")
        return int(cur.fetchone()[0])
    finally:
        conn.close()


def transfer_no(doc_id: int) -> str:
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select transfer_no from inv_transfer where id = %s", [doc_id])
        row = cur.fetchone()
        return row[0] if row else ""
    finally:
        conn.close()


def status_of(doc_id: int) -> str:
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select status from inv_transfer where id = %s", [doc_id])
        row = cur.fetchone()
        return str(row[0]) if row else ""
    finally:
        conn.close()


def items_of(doc_id: int) -> list[tuple]:
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select item_id, qty from inv_transfer_item where transfer_id = %s order by id", [doc_id])
        return [(r[0], Decimal(str(r[1]))) for r in cur.fetchall()]
    finally:
        conn.close()


def create(items: list[dict], frm: int = FROM_WH, to: int = TO_WH, remark: str = "M2-05 验收"):
    payload = {
        "fromWarehouseId": frm, "toWarehouseId": to, "transferDate": TODAY,
        "remark": remark, "items": items,
    }
    r = call("POST", "/erp/transfer", payload)
    return int(r["data"]) if r.get("code") == 200 and r.get("data") else None


def reverse(doc_id: int, reason: str, reverse_type: str = "MISTAKE"):
    """红冲 reason 可能含中文，必须 urlencode；直接拼 URL 会触发 ascii 编码错误。"""
    query = urllib.parse.urlencode({"reason": reason, "reverseType": reverse_type})
    return call("POST", f"/erp/transfer/reverse/{doc_id}?{query}")


def cleanup_leftovers():
    """上一轮异常中断可能留下已过账的验收单据，先红冲回退，保证基线干净、可复跑。"""
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select id from inv_transfer where status = '1' and remark like 'ac10%'")
        ids = [int(r[0]) for r in cur.fetchall()]
    finally:
        conn.close()
    for doc_id in ids:
        r = reverse(doc_id, "清理上轮遗留单据")
        print(f"   清理遗留已过账单据 {doc_id}: code={r.get('code')}")
    return len(ids)


def export_xlsx(params: dict, token: str) -> tuple[bytes, str]:
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(
        BASE + "/erp/transfer/export", data=data, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded", "clientid": CID,
                 "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(), r.headers.get("Content-Type", "")


def cleanup_drafts() -> None:
    """删掉本轮产生的草稿单据（无流水、无库存影响），保留有流水佐证的历史单据。"""
    if not DRAFT_IDS:
        return
    conn = db()
    try:
        cur = conn.cursor()
        holders = ",".join(["%s"] * len(DRAFT_IDS))
        cur.execute(f"delete from inv_transfer_item where transfer_id in ({holders})", DRAFT_IDS)
        cur.execute(f"delete from inv_transfer where id in ({holders}) and status = '0'", DRAFT_IDS)
    finally:
        conn.close()


def main() -> int:
    global TOKEN, TEST_TOKEN
    TOKEN = login("admin") or ""
    TEST_TOKEN = login("test") or ""
    if not TOKEN or not TEST_TOKEN:
        print("[FAIL] 登录失败，检查 Redis / 后端 / 账号")
        return 1

    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("""select count(*) from information_schema.tables
                       where table_schema = 'ry-erp' and table_name in ('inv_transfer','inv_transfer_item')""")
        tables_ok = cur.fetchone()[0] == 2
    finally:
        conn.close()
    check("前置：两张调拨表已落库", tables_ok)
    if not tables_ok:
        return 1

    cleanup_leftovers()
    whs = (FROM_WH, TO_WH)
    s0 = snapshot(ITEM, whs)
    logs0 = log_count()
    docs0 = doc_count()
    print(f"   基线：from={s0.get((ITEM, FROM_WH))} to={s0.get((ITEM, TO_WH))} 流水={logs0} 单据={docs0}")

    try:
        # ---------------- AC-1 草稿不动库存 + 同物料合并 ----------------
        draft = create([{"itemId": ITEM, "qty": 2}, {"itemId": ITEM, "qty": 3}], remark="draft_merge")
        check("#draft_no_stock_change 建草稿成功", draft is not None)
        if draft:
            DRAFT_IDS.append(draft)
            s = snapshot(ITEM, whs)
            check("#draft_no_stock_change 两仓库存与 locked 均未变", s == s0 and log_count() == logs0,
                  f"logs={log_count()}")
            lines = items_of(draft)
            check("#draft_no_stock_change 同物料合并成 1 行且数量=5",
                  len(lines) == 1 and lines[0][1] == Decimal("5"), f"lines={lines}")
            check("#draft_no_stock_change 列表状态为草稿", status_of(draft) == "0")

        # ---------------- AC-2 五类非法入参 ----------------
        invalid_cases = [
            ("源仓=目标仓", {"fromWarehouseId": FROM_WH, "toWarehouseId": FROM_WH, "transferDate": TODAY,
                          "items": [{"itemId": ITEM, "qty": 1}]}),
            ("仓库不存在", {"fromWarehouseId": FROM_WH, "toWarehouseId": 999999999, "transferDate": TODAY,
                         "items": [{"itemId": ITEM, "qty": 1}]}),
            ("物料不存在", {"fromWarehouseId": FROM_WH, "toWarehouseId": TO_WH, "transferDate": TODAY,
                         "items": [{"itemId": 999999999, "qty": 1}]}),
            ("数量 <= 0", {"fromWarehouseId": FROM_WH, "toWarehouseId": TO_WH, "transferDate": TODAY,
                        "items": [{"itemId": ITEM, "qty": -1}]}),
            ("明细为空", {"fromWarehouseId": FROM_WH, "toWarehouseId": TO_WH, "transferDate": TODAY,
                      "items": []}),
        ]
        for title, payload in invalid_cases:
            r = call("POST", "/erp/transfer", payload)
            check(f"#validation_reject {title} 被拒绝", r.get("code") != 200,
                  f"code={r.get('code')} msg={r.get('msg')}")
        check("#validation_reject 非法请求未落任何单据", doc_count() == docs0 + (1 if draft else 0),
              f"docs={doc_count()}")

        # ---------------- AC-3 过账一进一出 ----------------
        qty = Decimal("7")
        posted = create([{"itemId": ITEM, "qty": float(qty)}], remark="ac3_post")
        check("#post_two_legs 建单成功", posted is not None)
        if posted:
            no = transfer_no(posted)
            POSTED_NOS.append(no)
            before = snapshot(ITEM, whs)
            r = call("POST", f"/erp/transfer/post/{posted}")
            check("#post_two_legs 过账接口 200", r.get("code") == 200, f"msg={r.get('msg')}")
            after = snapshot(ITEM, whs)
            f0, f1 = before[(ITEM, FROM_WH)][0], after[(ITEM, FROM_WH)][0]
            t0, t1 = before[(ITEM, TO_WH)][0], after[(ITEM, TO_WH)][0]
            check("#post_two_legs 源仓 -7 / 目标仓 +7 / 合计守恒",
                  f0 - f1 == qty and t1 - t0 == qty and (f0 + t0) == (f1 + t1),
                  f"from {f0}->{f1}, to {t0}->{t1}")
            check("#post_two_legs locked_qty 全程不变",
                  before[(ITEM, FROM_WH)][1] == after[(ITEM, FROM_WH)][1]
                  and before[(ITEM, TO_WH)][1] == after[(ITEM, TO_WH)][1])
            lg = logs_of(no)
            types = {x[0] for x in lg}
            check("#post_two_legs 新增 2 条 TRANSFER_OUT/IN 流水且 biz_no=单号",
                  len(lg) == 2 and types == {"TRANSFER_OUT", "TRANSFER_IN"}
                  and sorted(x[2] for x in lg) == [-qty, qty], f"logs={lg}")
            check("#post_two_legs 单据状态 = 已过账", status_of(posted) == "1")

            # ---------------- AC-4 幂等保护 ----------------
            r2 = call("POST", f"/erp/transfer/post/{posted}")
            check("#idempotent_guard 重复过账被拒且文案正确",
                  r2.get("code") != 200 and "不能重复过账" in str(r2.get("msg", "")),
                  f"msg={r2.get('msg')}")
            if draft:
                rd = reverse(draft, "草稿不允许红冲")
                check("#idempotent_guard 草稿单红冲被拒", rd.get("code") != 200,
                      f"msg={rd.get('msg')}")

            # ---------------- AC-6 红冲回退 ----------------
            logs_before_rev = len(logs_of(no))
            rv = reverse(posted, "验收红冲")
            check("#reverse_restore 红冲接口 200", rv.get("code") == 200, f"msg={rv.get('msg')}")
            restored = snapshot(ITEM, whs)
            check("#reverse_restore 两仓库存精确回到过账前", restored == before,
                  f"from={restored.get((ITEM, FROM_WH))} to={restored.get((ITEM, TO_WH))}")
            lg2 = logs_of(no)
            check("#reverse_restore 新增 2 条 TRANSFER_REVERSE 流水",
                  len(lg2) == logs_before_rev + 2
                  and [x[0] for x in lg2[logs_before_rev:]] == ["TRANSFER_REVERSE", "TRANSFER_REVERSE"],
                  f"total logs={len(lg2)}")
            check("#reverse_restore 单据状态 = 已红冲", status_of(posted) == "2")
            rv2 = reverse(posted, "重复红冲校验")
            check("#idempotent_guard 重复红冲被拒且文案正确",
                  rv2.get("code") != 200 and "不能重复红冲" in str(rv2.get("msg", "")),
                  f"msg={rv2.get('msg')}")

            # ---------------- 列表筛选 ----------------
            lst = call("GET", f"/erp/transfer/list?pageNum=1&pageSize=10&transferNo={no}")
            check("#list_filter 单号筛选命中 1 张", lst.get("code") == 200
                  and len(lst.get("data", {}).get("rows", [])) == 1)
            st = call("GET", f"/erp/transfer/list?pageNum=1&pageSize=10&status=2&fromWarehouseId={FROM_WH}")
            check("#list_filter 状态+源仓筛选包含该红冲单",
                  any(str(x.get("id")) == str(posted) for x in st.get("data", {}).get("rows", [])))

        # ---------------- AC-5 库存不足 / 已锁定量 ----------------
        s_before = snapshot(ITEM, whs)
        n_before = log_count()
        big = create([{"itemId": ITEM, "qty": 999999}], remark="ac5_too_much")
        if big:
            DRAFT_IDS.append(big)
            r = call("POST", f"/erp/transfer/post/{big}")
            check("#insufficient_rollback 库存不足被拒", r.get("code") != 200,
                  f"msg={r.get('msg')}")
            check("#insufficient_rollback 两仓与流水零变化（事务回滚）",
                  snapshot(ITEM, whs) == s_before and log_count() == n_before,
                  f"logs={log_count()}")
            check("#insufficient_rollback 单据仍是草稿", status_of(big) == "0")

        # locked_qty=20、available=593：调拨 600 必须被 after < locked 规则拒绝
        locked = snapshot(ITEM, (FROM_WH,))[(ITEM, FROM_WH)][1]
        qty_lock = int(s_before[(ITEM, FROM_WH)][0]) - int(locked) + 7
        lock_doc = create([{"itemId": ITEM, "qty": qty_lock}], remark="ac5_locked")
        if lock_doc:
            DRAFT_IDS.append(lock_doc)
            r = call("POST", f"/erp/transfer/post/{lock_doc}")
            check("#insufficient_rollback 超过可用量（吃掉已锁定库存）被拒",
                  r.get("code") != 200 and "库存不足" in str(r.get("msg", "")),
                  f"qty={qty_lock} locked={locked} msg={r.get('msg')}")
            check("#insufficient_rollback 已锁定用例同样零变化",
                  snapshot(ITEM, whs) == s_before and log_count() == n_before)

        # ---------------- AC-8 权限 ----------------
        p1 = call("GET", "/erp/transfer/list?pageNum=1&pageSize=5", token=TEST_TOKEN)
        p2 = call("POST", "/erp/transfer", {
            "fromWarehouseId": FROM_WH, "toWarehouseId": TO_WH, "transferDate": TODAY,
            "items": [{"itemId": ITEM, "qty": 1}]}, token=TEST_TOKEN)
        p3 = call("POST", "/erp/transfer/post/1", token=TEST_TOKEN)
        check("#permission test 列表 / 建单 / 过账均 403",
              p1.get("code") == 403 and p2.get("code") == 403 and p3.get("code") == 403,
              f"list={p1.get('code')} add={p2.get('code')} post={p3.get('code')}")
        check("#permission admin 列表 200", call("GET", "/erp/transfer/list?pageNum=1&pageSize=5").get("code") == 200)

        # ---------------- AC-9 导出 ----------------
        if POSTED_NOS:
            try:
                raw, ctype = export_xlsx({"transferNo": POSTED_NOS[0]}, TOKEN)
                with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                    has_sheet = any(n.startswith("xl/worksheets") for n in zf.namelist())
                check("#export 返回合法 xlsx（含 xl/worksheets）",
                      len(raw) > 1000 and has_sheet, f"bytes={len(raw)} ctype={ctype}")
            except Exception as e:  # noqa: BLE001
                check("#export 返回合法 xlsx（含 xl/worksheets）", False, str(e))

        # ---------------- AC-10 并发 ----------------
        cqty = Decimal("3")
        dup = create([{"itemId": ITEM, "qty": 3}], remark="ac10_same_doc")
        if dup:
            base = snapshot(ITEM, whs)
            with ThreadPoolExecutor(max_workers=2) as pool:
                rs = list(pool.map(lambda _: call("POST", f"/erp/transfer/post/{dup}", timeout=60), range(2)))
            succ = sum(1 for r in rs if r.get("code") == 200)
            after = snapshot(ITEM, whs)
            check("#concurrency 同一单据并发过账恰好 1 次成功（行锁防双扣）",
                  succ == 1, f"success={succ} codes={[r.get('code') for r in rs]}")
            check("#concurrency 重复过账时库存只扣一次",
                  base[(ITEM, FROM_WH)][0] - after[(ITEM, FROM_WH)][0] == cqty
                  and after[(ITEM, TO_WH)][0] - base[(ITEM, TO_WH)][0] == cqty)
            if succ:
                reverse(dup, "并发验收回退")
            POSTED_NOS.append(transfer_no(dup))

        two = [create([{"itemId": ITEM, "qty": 3}], remark=f"ac10_two_{i}") for i in range(2)]
        if all(two):
            base = snapshot(ITEM, whs)
            with ThreadPoolExecutor(max_workers=2) as pool:
                rs = list(pool.map(lambda d: call("POST", f"/erp/transfer/post/{d}", timeout=60), two))
            succ = sum(1 for r in rs if r.get("code") == 200)
            after = snapshot(ITEM, whs)
            check("#concurrency 两张不同单据并发过账均成功且无负库存",
                  succ == 2 and after[(ITEM, FROM_WH)][0] >= 0
                  and base[(ITEM, FROM_WH)][0] - after[(ITEM, FROM_WH)][0] == cqty * succ
                  and after[(ITEM, TO_WH)][0] - base[(ITEM, TO_WH)][0] == cqty * succ,
                  f"success={succ}")
            for d in two:
                POSTED_NOS.append(transfer_no(d))
                reverse(d, "并发验收回退")
            check("#concurrency 红冲后库存回到并发前", snapshot(ITEM, whs) == base)

        # ---------------- AC-7 库存对账 ----------------
        chk = call("GET", "/erp/stock/check")
        check("#stock_reconcile /erp/stock/check = 0",
              chk.get("code") == 200 and chk.get("data") == 0, f"data={chk.get('data')}")
        conn = db()
        try:
            cur = conn.cursor()
            cur.execute("""select count(*) from (
                             select s.id from inv_stock s
                             left join (select item_id, warehouse_id, batch_no, sum(change_qty) total
                                        from inv_stock_log group by item_id, warehouse_id, batch_no) l
                               on l.item_id = s.item_id and l.warehouse_id = s.warehouse_id
                              and l.batch_no = s.batch_no
                             where s.qty <> ifnull(l.total, 0)
                           ) t""")
            mismatch = int(cur.fetchone()[0])
        finally:
            conn.close()
        check("#stock_reconcile DB 直接汇总流水与余额逐仓一致", mismatch == 0, f"mismatch={mismatch}")
        per_doc_ok = True
        for no in POSTED_NOS:
            lg = logs_of(no)
            per_doc_ok &= len(lg) == 4 and sum(1 for x in lg if x[0] == "TRANSFER_REVERSE") == 2
        check("#stock_reconcile 本轮每张单都有完整过账+红冲流水（4 条含 2 条冲正）",
              per_doc_ok, f"docs={len(POSTED_NOS)}")
        total_delta = sum((x[2] for no in POSTED_NOS for x in logs_of(no)), Decimal("0"))
        check("#stock_reconcile 本轮全部调拨流水净额 = 0（过账均已红冲）",
              total_delta == 0, f"delta={total_delta}")
        final = snapshot(ITEM, whs)
        check("#stock_reconcile 两仓库存回到脚本开始前", final == s0,
              f"from={final.get((ITEM, FROM_WH))} to={final.get((ITEM, TO_WH))}")

    finally:
        cleanup_drafts()

    print("\n结论：" + ("调拨链路正常（全部检查项通过）" if ok_all else "存在 FAIL，需修复后重跑"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
