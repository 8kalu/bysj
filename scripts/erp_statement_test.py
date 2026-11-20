# -*- coding: utf-8 -*-
"""M2-01 供应商对账单验收：AC-1~AC-10（真实 API + 数据库交叉验证）。

覆盖：
  AC-1  草稿单不参与        #draft_excluded
  AC-2  原币 × 汇率 = 本币  #currency_convert
  AC-3  红冲单不计入净额    #reverse_net
  AC-4  本币合计 / 币种小计 #summary
  AC-5  跨月隔离            #month_isolation
  AC-6  供应商筛选          #supplier_filter
  AC-7  无单入库不参与      #unordered_excluded
  AC-8  与数据库直接汇总一致 #db_crosscheck
  AC-9  无权限 403          #permission
  AC-10 导出合法 xlsx       #export
另验：month 格式校验、库存对账 /erp/stock/check = 0。

前置：Redis + 后端 8080（新 jar）已启动，data/sql/erp_statement_menu.sql 已执行。
运行：env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY python scripts/erp_statement_test.py

本脚本造的单据一律显式传 currency/exchangeRate，避免制造 rate=1 外币脏单；
无单入库夹具在 finally 中删除，不留残余数据。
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
from datetime import date, timedelta
from decimal import Decimal

BASE = "http://127.0.0.1:8080"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000001
WAREHOUSE = 2000001
SUPPLIER_CNY = 3000001
SUPPLIER_USD = 3000002
USERS = {"admin": "admin123", "test": "666666"}

TODAY = date.today()
MONTH = TODAY.strftime("%Y-%m")
PREV_MONTH = (TODAY.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
TODAY_S = TODAY.strftime("%Y-%m-%d")
UNORDERED_NO = "STMT_UNORDERED_TEST"

TOKEN = ""
ok_all = True


def call(method: str, path: str, body=None, token: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CID}
    tk = token if token is not None else TOKEN
    if tk:
        headers["Authorization"] = "Bearer " + tk
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}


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


def statement(month: str, supplier_id: int | None = None, token: str | None = None) -> dict:
    path = f"/erp/statement/supplier?month={month}"
    if supplier_id:
        path += f"&supplierId={supplier_id}"
    return call("GET", path, token=token)


def create_posted(supplier_id: int, currency: str, rate: float, qty: int, price: float, remark: str) -> int | None:
    """采购单 → 审核 → 入库 → 过账，返回入库单 id。"""
    po = call("POST", "/erp/po", {
        "supplierId": supplier_id, "orderDate": TODAY_S, "expectDate": TODAY_S,
        "currency": currency, "exchangeRate": rate, "remark": remark,
        "items": [{"itemId": ITEM, "qty": qty, "price": price}],
    })
    if po.get("code") != 200:
        print("  建采购单失败:", po.get("msg"))
        return None
    po_id = po["data"]
    items = call("GET", f"/erp/po/{po_id}/items")
    if items.get("code") != 200 or not items.get("data"):
        print("  查订单明细失败:", items.get("msg"))
        return None
    oi = items["data"][0]["id"]
    audited = call("POST", f"/erp/po/audit/{po_id}")
    if audited.get("code") != 200:
        print("  审核失败:", audited.get("msg"))
        return None
    rc = call("POST", "/erp/receipt", {
        "orderId": po_id, "warehouseId": WAREHOUSE, "receiptDate": TODAY_S,
        "items": [{"orderItemId": oi, "realQty": qty}],
    })
    rc_id = rc.get("data")
    if rc_id is None:
        print("  建入库单失败:", rc.get("msg"))
        return None
    posted = call("POST", f"/erp/receipt/post/{rc_id}")
    if posted.get("code") != 200:
        print("  过账失败:", posted.get("msg"))
        return None
    return rc_id


def create_draft(remark: str) -> int | None:
    """建一张草稿入库单（不过账），用于 AC-1。"""
    po = call("POST", "/erp/po", {
        "supplierId": SUPPLIER_CNY, "orderDate": TODAY_S,
        "currency": "CNY", "exchangeRate": 1, "remark": remark,
        "items": [{"itemId": ITEM, "qty": 3, "price": 7}],
    })
    po_id = po.get("data")
    if not po_id:
        return None
    items = call("GET", f"/erp/po/{po_id}/items")
    oi = items["data"][0]["id"]
    call("POST", f"/erp/po/audit/{po_id}")
    rc = call("POST", "/erp/receipt", {
        "orderId": po_id, "warehouseId": WAREHOUSE, "receiptDate": TODAY_S,
        "items": [{"orderItemId": oi, "realQty": 3}],
    })
    return rc.get("data")


def db_connect():
    sys.path.insert(0, "assistant/libs")
    import pymysql
    return pymysql.connect(host="127.0.0.1", port=3306, user="ruoyi",
                           password="ruoyi123", database="ry-erp", charset="utf8mb4",
                           autocommit=True)


def db_crosscheck(rc_ids: list[int]) -> Decimal:
    """AC-8：数据库直接汇总本月指定单据的本位币净额。"""
    conn = db_connect()
    try:
        cur = conn.cursor()
        holders = ",".join(["%s"] * len(rc_ids))
        cur.execute(f"""
            select sum(case when r.status = '2' then 0 else 1 end
                       * (ri.real_qty * oi.price) * o.exchange_rate)
            from po_receipt r
            join po_order o on o.id = r.order_id and o.del_flag = '0'
            join po_receipt_item ri on ri.receipt_id = r.id
            join po_order_item oi on oi.id = ri.order_item_id
            where r.del_flag = '0' and r.status in ('1','2')
              and date_format(r.receipt_date, '%%Y-%%m') = %s
              and r.id in ({holders})
        """, [MONTH, *rc_ids])
        row = cur.fetchone()
        return Decimal(str(row[0] or 0))
    finally:
        conn.close()


def export_xlsx(month: str, token: str) -> tuple[bytes, str]:
    data = urllib.parse.urlencode({"month": month}).encode()
    req = urllib.request.Request(
        BASE + "/erp/statement/export", data=data, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "clientid": CID, "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(), r.headers.get("Content-Type", "")


def line_of(data: dict, rc_id: int) -> dict | None:
    return next((x for x in data.get("data", {}).get("lines", []) if x["receiptId"] == rc_id), None)


def main() -> int:
    global TOKEN
    TOKEN = login("admin") or ""
    if not TOKEN:
        check("登录 admin", False)
        return 1
    check("登录 admin", True)

    base = statement(MONTH)
    check("对账单接口可用", base.get("code") == 200, str(base.get("msg") or ""))
    if base.get("code") != 200:
        return 1
    base_total = Decimal(str(base["data"]["totalBase"]))
    base_ids = {x["receiptId"] for x in base["data"]["lines"]}
    print(f"  基线：{MONTH} 已有 {len(base_ids)} 张单，本币合计 {base_total}")

    # 造两张单：CNY 100 ×1 = 100；USD 100 ×7.12 = 712
    print(f"\n--- 造数（{TODAY_S}）---")
    rc_cny = create_posted(SUPPLIER_CNY, "CNY", 1, 10, 10, "M2-01对账测试-本币")
    rc_usd = create_posted(SUPPLIER_USD, "USD", 7.12, 5, 20, "M2-01对账测试-外币")
    check("造两张已过账入库单", rc_cny is not None and rc_usd is not None, f"rc_cny={rc_cny} rc_usd={rc_usd}")
    if rc_cny is None or rc_usd is None:
        return 1
    draft_id = create_draft("M2-01对账测试-草稿")

    s1 = statement(MONTH)
    d1 = s1.get("data", {})
    new_lines = [x for x in d1.get("lines", []) if x["receiptId"] in (rc_cny, rc_usd)]
    check("AC-1 两张已过账单据进入对账单", len(new_lines) == 2, f"命中 {len(new_lines)} 行")
    check("AC-1 草稿单不参与 #draft_excluded", draft_id is not None and line_of(s1, draft_id) is None,
          f"draft_id={draft_id}")

    cny_line = line_of(s1, rc_cny)
    usd_line = line_of(s1, rc_usd)
    check("AC-2 本币单金额 #currency_convert",
          cny_line is not None and abs(Decimal(str(cny_line["amount"])) - Decimal("100")) < Decimal("0.01")
          and abs(Decimal(str(cny_line["amountBase"])) - Decimal("100")) < Decimal("0.01"),
          f"amount={cny_line and cny_line['amount']} base={cny_line and cny_line['amountBase']}")
    check("AC-2 外币单金额与汇率换算 #currency_convert",
          usd_line is not None and abs(Decimal(str(usd_line["exchangeRate"])) - Decimal("7.12")) < Decimal("0.000001")
          and abs(Decimal(str(usd_line["amount"])) - Decimal("100")) < Decimal("0.01")
          and abs(Decimal(str(usd_line["amountBase"])) - Decimal("712")) < Decimal("0.01"),
          f"amount={usd_line and usd_line['amount']} rate={usd_line and usd_line['exchangeRate']} base={usd_line and usd_line['amountBase']}")

    delta1 = Decimal(str(d1["totalBase"])) - base_total
    check("AC-4 本币合计增量 = 812 #summary", abs(delta1 - Decimal("812")) < Decimal("0.01"), f"增量={delta1}")
    cur_map = {x["currency"]: x for x in d1.get("byCurrency", [])}
    base_cur = {x["currency"]: Decimal(str(x["totalBase"])) for x in base["data"].get("byCurrency", [])}
    usd_delta = Decimal(str(cur_map.get("USD", {}).get("totalBase", 0))) - base_cur.get("USD", Decimal(0))
    check("AC-4 按币种小计（增量口径，支持重复运行）#summary",
          abs(usd_delta - Decimal("712")) < Decimal("0.01") and "CNY" in cur_map,
          f"USD 增量={usd_delta} 全量小计={[(k, v['totalBase']) for k, v in cur_map.items()]}")

    # AC-8 数据库交叉验证（在红冲前，两张单都是已过账）
    dbv = db_crosscheck([rc_cny, rc_usd])
    check("AC-8 接口金额与数据库直接汇总一致 #db_crosscheck",
          abs(dbv - Decimal("812")) < Decimal("0.01"), f"DB 汇总={dbv}")

    # AC-3 红冲本币单
    print("\n--- 红冲 ---")
    reason = urllib.parse.quote("对账测试红冲", safe="")
    rev = call("POST", f"/erp/receipt/reverse/{rc_cny}?reason={reason}&reverseType=MISTAKE")
    check("红冲本币入库单", rev.get("code") == 200, str(rev.get("msg") or ""))
    s2 = statement(MONTH)
    d2 = s2.get("data", {})
    rev_line = line_of(s2, rc_cny)
    check("AC-3 红冲行可追溯但金额置 0 #reverse_net",
          rev_line is not None and Decimal(str(rev_line["amountBase"])) == 0
          and rev_line["statusText"] == "已红冲" and rev_line["status"] == "2",
          f"statusText={rev_line and rev_line['statusText']} base={rev_line and rev_line['amountBase']}")
    delta2 = Decimal(str(d2["totalBase"])) - base_total
    check("AC-3 合计按净额扣减 = 712（不双扣）#reverse_net",
          abs(delta2 - Decimal("712")) < Decimal("0.01"), f"红冲后增量={delta2}")
    check("AC-3 红冲单不计入有效单据数 #reverse_net",
          d2["totalDocs"] - base.get("data", {}).get("totalDocs", 0) == 1,
          f"totalDocs={d2['totalDocs']}")

    # AC-5 跨月隔离
    prev = statement(PREV_MONTH)
    prev_ids = {x["receiptId"] for x in prev.get("data", {}).get("lines", [])}
    check("AC-5 跨月隔离 #month_isolation",
          prev.get("code") == 200 and rc_cny not in prev_ids and rc_usd not in prev_ids,
          f"{PREV_MONTH} 行数={len(prev_ids)}")

    # AC-6 供应商筛选
    only_usd = statement(MONTH, SUPPLIER_USD)
    usd_ids = {x["receiptId"] for x in only_usd.get("data", {}).get("lines", [])}
    check("AC-6 供应商筛选 #supplier_filter",
          only_usd.get("code") == 200 and rc_usd in usd_ids and rc_cny not in usd_ids,
          f"筛出 {len(usd_ids)} 行")

    # AC-7 无单入库夹具
    print("\n--- 无单入库夹具 ---")
    conn = db_connect()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM po_receipt WHERE receipt_no = %s", (UNORDERED_NO,))
        fixture_id = 9000000000000000000 + int(time.time()) % 100000
        cur.execute("""INSERT INTO po_receipt
            (id, receipt_no, order_id, warehouse_id, receipt_date, status, del_flag, create_time)
            VALUES (%s, %s, NULL, %s, %s, '1', '0', now())""",
                    (fixture_id, UNORDERED_NO, WAREHOUSE, TODAY_S))
        s3 = statement(MONTH)
        ids3 = {x["receiptId"] for x in s3.get("data", {}).get("lines", [])}
        check("AC-7 无单入库单不参与对账 #unordered_excluded", fixture_id not in ids3,
              f"fixture_id={fixture_id}")
    finally:
        conn.cursor().execute("DELETE FROM po_receipt WHERE receipt_no = %s", (UNORDERED_NO,))
        conn.close()

    # AC-9 权限
    test_token = login("test") or ""
    denied = statement(MONTH, token=test_token)
    check("AC-9 无权限账号被拒 #permission",
          bool(test_token) and denied.get("code") not in (200, None),
          f"code={denied.get('code')} msg={denied.get('msg')}")

    # AC-10 导出
    print("\n--- 导出 ---")
    try:
        raw, ctype = export_xlsx(MONTH, TOKEN)
    except Exception as exc:  # noqa: BLE001
        raw, ctype = b"", f"导出异常: {exc}"
    valid_zip = raw[:2] == b"PK" and zipfile.is_zipfile(io.BytesIO(raw))
    check("AC-10 导出合法 xlsx #export", valid_zip and len(raw) > 1000,
          f"size={len(raw)} content-type={ctype}")
    if valid_zip:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check("AC-10 xlsx 含工作表内容 #export", any("xl/worksheets" in n for n in z.namelist()))

    # 参数校验与库存对账
    bad = statement("2026-13")
    check("月份格式非法被拒", bad.get("code") != 200, str(bad.get("msg") or ""))
    chk = call("GET", "/erp/stock/check")
    check("库存对账 /erp/stock/check = 0", chk.get("code") == 200 and chk.get("data") == 0,
          str(chk.get("data")))

    print("\n结论:", "对账单链路正常" if ok_all else "存在失败项")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
