# -*- coding: utf-8 -*-
"""M2-04 无单收发货验收：AC-1~AC-11（真实 API + 数据库交叉验证 + 并发 + 权限）。

覆盖：
  AC-1/2  无单入库/出库草稿、字段为 null、库存零变化   #draft_receipt / #draft_shipment
  AC-3    五类非法入参被拒且不落数据                    #validation_reject
  AC-4    同一物料多行合并                              #item_merge
  AC-5/6  过账库存增减、流水类型、locked 不变、订单零变化 #post_receipt / #post_shipment
  AC-7    库存不足 / 吃掉已锁定量整单回滚                #insufficient_rollback
  AC-8/9  红冲回退 + 二次红冲拒绝（含 M2-03 AC-10）     #reverse_receipt / #reverse_shipment
  AC-10   库存对账 0、无单单不进供应商对账单             #stock_reconcile / #statement_excluded
  AC-11   并发恰好 1 次成功、无权限 403                 #concurrency / #permission
另验：明细导出合法 xlsx、状态机、列表 orderId 为空。

前置：Redis + 后端 8080（含 M2-04 的新 jar）已启动，data/sql/erp_unordered_schema.sql 已执行。
运行：env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY -u ALL_PROXY \
        python scripts/erp_unordered_test.py

数据约定：所有单据 remark 以「M2-04验收」开头；本轮已过账单据一律红冲，
          草稿单在 cleanup() 中删除，使库存与流水回到脚本开始前，脚本可重复运行。
权限说明：test / test1 账号原本已被授予 erp:receipt:add 与 erp:shipment:add。
          为不破坏既有回归脚本，本脚本临时撤销 test 的这两项授权 → 验 403 → finally 恢复。
"""
from __future__ import annotations

import io
import json
import sys
import time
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
WAREHOUSE = 2000001
USERS = {"admin": "admin123", "test": "666666"}
TODAY = date.today().isoformat()
MONTH = TODAY[:7]
MARK = "M2-04验收"
RUN = f"{MARK}_{int(time.time() * 1000)}"

TOKEN = ""
ok_all = True
DOC_IDS: dict[str, list[int]] = {"receipt": [], "shipment": []}
POSTED_NOS: dict[str, list[str]] = {"receipt": [], "shipment": []}

# kind -> 主表, 明细表, 明细外键, 单号列
TABLES = {
    "receipt": ("po_receipt", "po_receipt_item", "receipt_id", "receipt_no"),
    "shipment": ("so_shipment", "so_shipment_item", "shipment_id", "shipment_no"),
}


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


def raw_post(path: str, params: dict) -> bytes:
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=b"", method="POST", headers={
        "Content-Type": "application/json", "clientid": CID,
        "Authorization": "Bearer " + TOKEN,
    })
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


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


def sql_one(query: str, args: list | None = None):
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute(query, args or [])
        return cur.fetchone()
    finally:
        conn.close()


def sql_all(query: str, args: list | None = None):
    conn = db()
    try:
        cur = conn.cursor()
        cur.execute(query, args or [])
        return cur.fetchall()
    finally:
        conn.close()


def stock() -> tuple[Decimal, Decimal]:
    row = sql_one("""select qty, locked_qty from inv_stock
                     where item_id=%s and warehouse_id=%s and batch_no='-'""", [ITEM, WAREHOUSE])
    return (Decimal(str(row[0])), Decimal(str(row[1]))) if row else (Decimal("0"), Decimal("0"))


def log_count() -> int:
    return int(sql_one("select count(*) from inv_stock_log")[0])


def logs_of(biz_no: str) -> list[tuple]:
    return [(r[0], Decimal(str(r[1])), Decimal(str(r[2]))) for r in sql_all(
        """select biz_type, change_qty, change_locked from inv_stock_log
           where biz_no=%s order by id""", [biz_no])]


def doc_no(kind: str, did: int) -> str:
    tbl, _, _, no_col = TABLES[kind]
    row = sql_one(f"select {no_col} from {tbl} where id=%s", [did])
    return str(row[0]) if row else ""


def doc_status(kind: str, did: int) -> str:
    tbl = TABLES[kind][0]
    row = sql_one(f"select status from {tbl} where id=%s", [did])
    return str(row[0]) if row else ""


def items_of(kind: str, did: int) -> list[tuple]:
    _, child, fk, _ = TABLES[kind]
    return [(r[0], r[1], Decimal(str(r[2])), Decimal(str(r[3])), r[4]) for r in sql_all(
        f"select id, item_id, should_qty, real_qty, order_item_id from {child} where {fk}=%s order by id",
        [did])]


def doc_row(kind: str, did: int):
    tbl = TABLES[kind][0]
    return sql_one(f"select order_id, status, remark from {tbl} where id=%s", [did])


def order_fingerprint() -> tuple:
    """采购 + 销售订单的聚合指纹，用来证明无单流程完全没碰订单表。"""
    po = sql_one("select count(*), ifnull(sum(received_qty),0), ifnull(sum(qty),0) from po_order_item")
    so = sql_one("select count(*), ifnull(sum(shipped_qty),0), ifnull(sum(qty),0) from so_order_item")
    pos = sql_one("select count(*), ifnull(group_concat(concat(id,':',status) order by id separator ','),'') from po_order")
    sos = sql_one("select count(*), ifnull(group_concat(concat(id,':',status) order by id separator ','),'') from so_order")
    return (tuple(Decimal(str(x)) if isinstance(x, Decimal) else x for x in po),
            tuple(Decimal(str(x)) if isinstance(x, Decimal) else x for x in so), pos, sos)


def payload(kind: str, items: list[dict], tag: str, warehouse: int = WAREHOUSE,
            include_date: bool = True) -> dict:
    key = "receiptDate" if kind == "receipt" else "shipmentDate"
    body: dict = {"warehouseId": warehouse, "remark": f"{RUN}_{tag}", "items": items}
    if include_date:
        body[key] = TODAY
    return body


def create(kind: str, items: list[dict], tag: str, **kw) -> int | None:
    path = "/erp/receipt/unordered" if kind == "receipt" else "/erp/shipment/unordered"
    r = call("POST", path, payload(kind, items, tag, **kw))
    if r.get("code") == 200 and r.get("data"):
        did = int(r["data"])
        DOC_IDS[kind].append(did)
        return did
    print("    create failed:", r)
    return None


def post(kind: str, did: int, timeout: int = 40):
    return call("POST", f"/erp/{kind}/post/{did}", timeout=timeout)


def reverse(kind: str, did: int, reason: str = "验收红冲"):
    return call("POST", f"/erp/{kind}/reverse/{did}?reason={urllib.parse.quote(reason)}&reverseType=MISTAKE")


def cleanup() -> None:
    """清理本轮及历史遗留：已过账的红冲回退，草稿直接删主子表（草稿无库存流水）。"""
    conn = db()
    try:
        cur = conn.cursor()
        for kind, (tbl, child, fk, _) in TABLES.items():
            cur.execute(f"select id, status from {tbl} where remark like %s and order_id is null",
                        [MARK + "%"])
            for did, st in list(cur.fetchall()):
                if str(st) == "1":
                    rv = reverse(kind, int(did), "验收遗留清理")
                    if rv.get("code") != 200:
                        print(f"    清理红冲失败 {kind}#{did}: {rv}")
                elif str(st) == "0":
                    cur.execute(f"delete from {child} where {fk}=%s", [did])
                    cur.execute(f"delete from {tbl} where id=%s", [did])
    finally:
        conn.close()


def ddl_check() -> None:
    rows = sql_all("""select table_name, is_nullable from information_schema.columns
                      where table_schema='ry-erp' and column_name='order_item_id'
                        and table_name in ('po_receipt_item','so_shipment_item')""")
    check("#ddl 两张明细表 order_item_id 已放开为可空（D1）",
          len(rows) == 2 and all(str(r[1]).upper() == "YES" for r in rows), f"rows={rows}")


def permission_check() -> None:
    """无权限 403：未登录必拒；再临时撤销 test 的 add 授权验证真实 403，finally 恢复。"""
    add_perms = ("erp:receipt:add", "erp:shipment:add")
    for kind in ("receipt", "shipment"):
        path = "/erp/receipt/unordered" if kind == "receipt" else "/erp/shipment/unordered"
        r = call("POST", path, payload(kind, [{"itemId": ITEM, "qty": 1}], "perm_anon"), token="")
        denied = r.get("code") in (401, 403) or "登录" in str(r.get("msg") or "")
        check(f"#permission 未登录调用 {path} 被拒绝", denied,
              f"code={r.get('code')} msg={r.get('msg')}")

    conn = db()
    try:
        cur = conn.cursor()
        cur.execute("select menu_id from sys_menu where perms in (%s,%s)", list(add_perms))
        mids = [r[0] for r in cur.fetchall()]
        check("#permission sys_menu 中两个 add 权限点存在", len(mids) == 2, f"menu_ids={mids}")
        cur.execute("""select ur.role_id from sys_user_role ur join sys_user u on u.user_id=ur.user_id
                       where u.user_name='test'""")
        rids = [r[0] for r in cur.fetchall()]
        ph = ",".join(["%s"] * len(mids))
        saved: list[tuple] = []
        for rid in rids:
            cur.execute(f"select menu_id from sys_role_menu where role_id=%s and menu_id in ({ph})",
                        [rid, *mids])
            saved.extend((rid, r[0]) for r in cur.fetchall())
        try:
            for rid in rids:
                cur.execute(f"delete from sys_role_menu where role_id=%s and menu_id in ({ph})",
                            [rid, *mids])
            t2 = login("test")
            for kind in ("receipt", "shipment"):
                path = "/erp/receipt/unordered" if kind == "receipt" else "/erp/shipment/unordered"
                r = call("POST", path, payload(kind, [{"itemId": ITEM, "qty": 1}], "perm_test"), token=t2)
                denied = r.get("code") in (401, 403) or "权限" in str(r.get("msg") or "")
                check(f"#permission 撤销 add 授权后 test 调用 {path} 返回 403", denied,
                      f"code={r.get('code')} msg={r.get('msg')}")
        finally:
            for rid, mid in saved:
                cur.execute("""insert into sys_role_menu(role_id, menu_id) values(%s,%s)
                               on duplicate key update menu_id=menu_id""", [rid, mid])
            restored = sum(1 for rid, mid in saved if sql_one(
                "select count(*) from sys_role_menu where role_id=%s and menu_id=%s", [rid, mid])[0] == 1)
            check("#permission 授权已恢复（不影响既有回归）", restored == len(saved),
                  f"restored={restored}/{len(saved)}")
    finally:
        conn.close()


def main() -> int:
    global TOKEN, ok_all
    TOKEN = login("admin") or ""
    if not TOKEN:
        print("admin 登录失败，请确认后端 8080 已启动")
        return 1

    cleanup()
    ddl_check()
    s0 = stock()
    logs0 = log_count()
    ord0 = order_fingerprint()
    print(f"\n--- 基线 qty={s0[0]} locked={s0[1]} logs={logs0} ---")

    try:
        # ---------------- AC-11 权限 ----------------
        print("\n--- 权限 ---")
        permission_check()

        # ---------------- AC-3 非法入参 ----------------
        print("\n--- AC-3 非法入参 ---")
        before = {k: sql_one(f"select count(*) from {TABLES[k][0]}")[0] for k in TABLES}
        cases = [
            ("仓库不存在", "receipt", payload("receipt", [{"itemId": ITEM, "qty": 1}], "bad_wh", warehouse=999999999)),
            ("明细为空", "receipt", payload("receipt", [], "bad_empty")),
            ("数量为 0", "receipt", payload("receipt", [{"itemId": ITEM, "qty": 0}], "bad_qty")),
            ("物料不存在", "receipt", payload("receipt", [{"itemId": 999999999, "qty": 1}], "bad_item")),
            ("日期为空", "shipment", payload("shipment", [{"itemId": ITEM, "qty": 1}], "bad_date", include_date=False)),
        ]
        for label, kind, body in cases:
            path = "/erp/receipt/unordered" if kind == "receipt" else "/erp/shipment/unordered"
            r = call("POST", path, body)
            check(f"#validation_reject 「{label}」被拒绝", r.get("code") != 200,
                  f"code={r.get('code')} msg={r.get('msg')}")
        after = {k: sql_one(f"select count(*) from {TABLES[k][0]}")[0] for k in TABLES}
        check("#validation_reject 非法入参未落任何单据", before == after, f"{before} -> {after}")

        # ---------------- AC-1/2/4 草稿 ----------------
        print("\n--- AC-1/2/4 草稿建单 ---")
        r_id = create("receipt", [{"itemId": ITEM, "qty": 2}, {"itemId": ITEM, "qty": 3}], "draft_receipt")
        s_id = create("shipment", [{"itemId": ITEM, "qty": 3}], "draft_shipment")
        check("#draft_receipt 无单入库草稿创建成功", r_id is not None, f"id={r_id}")
        check("#draft_shipment 无单出库草稿创建成功", s_id is not None, f"id={s_id}")
        if not (r_id and s_id):
            return 1
        check("#draft_* 草稿不动库存 / 流水", stock() == s0 and log_count() == logs0,
              f"stock={stock()} logs={log_count()}")

        rr, sr = doc_row("receipt", r_id), doc_row("shipment", s_id)
        check("#draft_receipt 入库主表 order_id is null / 状态草稿",
              rr is not None and rr[0] is None and str(rr[1]) == "0", f"row={rr}")
        check("#draft_shipment 出库主表 order_id is null / 状态草稿",
              sr is not None and sr[0] is None and str(sr[1]) == "0", f"row={sr}")

        ri, si = items_of("receipt", r_id), items_of("shipment", s_id)
        check("#item_merge 同物料两行合并为 1 行且数量相加",
              len(ri) == 1 and ri[0][2] == Decimal("5") and ri[0][3] == Decimal("5"), f"items={ri}")
        check("#draft_receipt 明细 order_item_id is null、should=real",
              len(ri) == 1 and ri[0][4] is None, f"items={ri}")
        check("#draft_shipment 明细 order_item_id is null、should=real",
              len(si) == 1 and si[0][4] is None and si[0][2] == si[0][3], f"items={si}")

        lst = call("GET", "/erp/receipt/list?pageNum=1&pageSize=50&status=0")
        rows = (lst.get("data") or {}).get("rows") or []
        hit = next((x for x in rows if int(x.get("id", 0)) == r_id), None)
        check("#list_label 列表能查到无单入库单且 orderId 为空（前端标「无单」）",
              hit is not None and hit.get("orderId") is None, f"hit={hit}")

        # ---------------- AC-5/6 过账 ----------------
        print("\n--- AC-5/6 过账 ---")
        rp = post("receipt", r_id)
        r_no = doc_no("receipt", r_id)
        POSTED_NOS["receipt"].append(r_no)
        s1 = stock()
        check("#post_receipt 无单入库过账成功且状态 1",
              rp.get("code") == 200 and doc_status("receipt", r_id) == "1", f"resp={rp}")
        check("#post_receipt 库存精确 +5", s1[0] - s0[0] == Decimal("5") and s1[1] == s0[1],
              f"{s0} -> {s1}")
        rlogs = logs_of(r_no)
        check("#db_crosscheck PURCHASE_IN 流水 +5 且 biz_no = 入库单号",
              len(rlogs) == 1 and rlogs[0][0] == "PURCHASE_IN" and rlogs[0][1] == Decimal("5"),
              f"logs={rlogs}")
        check("#post_receipt 采购/销售订单表零变化", order_fingerprint() == ord0)

        sp = post("shipment", s_id)
        s_no = doc_no("shipment", s_id)
        POSTED_NOS["shipment"].append(s_no)
        s2 = stock()
        check("#post_shipment 无单出库过账成功且状态 1",
              sp.get("code") == 200 and doc_status("shipment", s_id) == "1", f"resp={sp}")
        check("#post_shipment 库存精确 -3 且 locked_qty 不变",
              s1[0] - s2[0] == Decimal("3") and s2[1] == s1[1], f"{s1} -> {s2}")
        slogs = logs_of(s_no)
        check("#db_crosscheck SALE_OUT 流水 -3、无 SALE_RELEASE、change_locked 全 0",
              len(slogs) == 1 and slogs[0][0] == "SALE_OUT" and slogs[0][1] == Decimal("-3")
              and slogs[0][2] == 0, f"logs={slogs}")
        check("#post_shipment 采购/销售订单表零变化", order_fingerprint() == ord0)

        # ---------------- AC-7 库存不足 / 已锁定量 ----------------
        print("\n--- AC-7 库存不足整单回滚 ---")
        cur_qty, cur_locked = stock()
        huge = create("shipment", [{"itemId": ITEM, "qty": 999999}], "insufficient")
        before_bad = (stock(), log_count(), doc_status("shipment", huge))
        rp_bad = post("shipment", huge)
        after_bad = (stock(), log_count(), doc_status("shipment", huge))
        check("#insufficient_rollback 库存不足被拒绝",
              rp_bad.get("code") != 200 and "库存不足" in str(rp_bad.get("msg") or ""),
              f"code={rp_bad.get('code')} msg={rp_bad.get('msg')}")
        check("#insufficient_rollback 库存/流水/单据状态零变化（事务回滚）",
              before_bad == after_bad, f"{before_bad} -> {after_bad}")
        over_avail = int(cur_qty - cur_locked) + 1
        eat = create("shipment", [{"itemId": ITEM, "qty": over_avail}], "eat_locked")
        eat_r = post("shipment", eat)
        check("#insufficient_rollback 吃掉可用量/已锁定量被拒绝",
              eat_r.get("code") != 200 and stock() == after_bad[0],
              f"qty={over_avail} locked={cur_locked} msg={eat_r.get('msg')}")

        # ---------------- AC-8/9 红冲 ----------------
        print("\n--- AC-8/9 红冲（含 M2-03 AC-10）---")
        rv = reverse("receipt", r_id, "验收红冲无单入库")
        s3 = stock()
        check("#reverse_receipt 无单入库红冲成功且状态 2",
              rv.get("code") == 200 and doc_status("receipt", r_id) == "2", f"resp={rv}")
        check("#reverse_receipt 库存精确回退 -5",
              s2[0] - s3[0] == Decimal("5") and s3[1] == s2[1], f"{s2} -> {s3}")
        rv_logs = logs_of(r_no)
        check("#reverse_receipt PURCHASE_REVERSE 流水 -5（共 2 条）",
              len(rv_logs) == 2 and sum(1 for x in rv_logs if x[0] == "PURCHASE_REVERSE") == 1,
              f"logs={rv_logs}")
        check("#reverse_receipt 订单表零变化（M2-03 AC-10 核心）",
              order_fingerprint() == ord0)
        check("#idempotent 无单入库二次红冲被拒绝", reverse("receipt", r_id).get("code") != 200)

        sv = reverse("shipment", s_id, "验收红冲无单出库")
        s4 = stock()
        check("#reverse_shipment 无单出库红冲成功且状态 2",
              sv.get("code") == 200 and doc_status("shipment", s_id) == "2", f"resp={sv}")
        check("#reverse_shipment 库存精确加回 +3 且 locked 不变",
              s4[0] - s3[0] == Decimal("3") and s4[1] == s3[1], f"{s3} -> {s4}")
        sv_logs = logs_of(s_no)
        check("#reverse_shipment SALE_REVERSE 流水 +3（共 2 条）",
              len(sv_logs) == 2 and sum(1 for x in sv_logs if x[0] == "SALE_REVERSE") == 1,
              f"logs={sv_logs}")
        check("#idempotent 无单出库二次红冲被拒绝", reverse("shipment", s_id).get("code") != 200)
        check("#reverse_* 订单表始终零变化", order_fingerprint() == ord0)

        # ---------------- AC-10 报表口径 / 导出 ----------------
        print("\n--- AC-10 报表口径 ---")
        stmt = call("GET", f"/erp/statement/supplier?month={MONTH}")
        lines = (stmt.get("data") or {}).get("lines") or []
        ids = {int(x["receiptId"]) for x in lines if x.get("receiptId") is not None}
        check("#statement_excluded 无单入库单不出现在供应商对账单",
              stmt.get("code") == 200 and r_id not in ids, f"docs={len(ids)} hit={r_id in ids}")
        try:
            raw = raw_post("/erp/receipt/export", {"receiptNo": r_no})
            valid = zipfile.is_zipfile(io.BytesIO(raw)) and len(raw) > 1000
            check("#export 明细导出返回合法 xlsx（含无单单）", valid, f"bytes={len(raw)}")
        except Exception as e:  # noqa: BLE001
            check("#export 明细导出返回合法 xlsx（含无单单）", False, f"error={e}")

        # ---------------- AC-11 并发 ----------------
        print("\n--- AC-11 并发重复过账 ---")
        dup = create("receipt", [{"itemId": ITEM, "qty": 2}], "concurrency")
        base = stock()
        with ThreadPoolExecutor(max_workers=2) as pool:
            rs = list(pool.map(lambda _: post("receipt", dup, timeout=60), range(2)))
        succ = sum(1 for r in rs if r.get("code") == 200)
        now = stock()
        check("#concurrency 同一无单单并发过账恰好 1 次成功",
              succ == 1, f"success={succ} codes={[r.get('code') for r in rs]}")
        check("#concurrency 库存只增加一次 +2", now[0] - base[0] == Decimal("2"),
              f"{base} -> {now}")
        dno = doc_no("receipt", dup)
        POSTED_NOS["receipt"].append(dno)
        if succ:
            check("#concurrency 并发单可正常红冲回退", reverse("receipt", dup).get("code") == 200
                  and stock() == base, f"stock={stock()}")

        # ---------------- AC-10 库存对账 ----------------
        print("\n--- AC-10 库存对账 ---")
        chk = call("GET", "/erp/stock/check")
        check("#stock_reconcile /erp/stock/check = 0",
              chk.get("code") == 200 and chk.get("data") == 0, f"data={chk.get('data')}")
        mismatch = int(sql_one("""select count(*) from (
                                    select s.id from inv_stock s
                                    left join (select item_id, warehouse_id, batch_no, sum(change_qty) total
                                               from inv_stock_log group by item_id, warehouse_id, batch_no) l
                                      on l.item_id=s.item_id and l.warehouse_id=s.warehouse_id
                                     and l.batch_no=s.batch_no
                                    where s.qty <> ifnull(l.total,0)) t""")[0])
        check("#stock_reconcile DB 逐仓流水汇总与余额一致", mismatch == 0, f"mismatch={mismatch}")
        all_nos = POSTED_NOS["receipt"] + POSTED_NOS["shipment"]
        delta = sum((x[1] for no in all_nos for x in logs_of(no)), Decimal("0"))
        check("#stock_reconcile 本轮全部过账+红冲流水净额 = 0", delta == 0,
              f"docs={len(all_nos)} delta={delta}")
        check("#stock_reconcile 库存回到脚本开始前", stock() == s0, f"{s0} -> {stock()}")
        check("#stock_reconcile 订单表指纹与脚本开始前完全一致", order_fingerprint() == ord0)
    finally:
        cleanup()

    print("\n结论：" + ("无单收发货链路正常（全部检查项通过）" if ok_all else "存在 FAIL，需修复后重跑"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
