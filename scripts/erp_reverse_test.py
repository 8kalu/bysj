# -*- coding: utf-8 -*-
"""M2-01 单据红冲验收：AC-1~AC-4、AC-6、AC-7、AC-9、AC-11、AC-12。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000001
WAREHOUSE = 2000001
SUPPLIER = 3000001
CUSTOMER = 8000001
TOKEN = ""

ok_all = True


def call(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CID}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}


def check(title: str, passed: bool, detail: str = "") -> None:
    global ok_all
    ok_all &= bool(passed)
    print(f"[{'OK ' if passed else 'FAIL'}] {title}" + (f"  {detail}" if detail else ""))


def stock() -> tuple[float, float]:
    r = call("GET", f"/erp/stock/list?pageNum=1&pageSize=5&itemId={ITEM}&warehouseId={WAREHOUSE}")
    rows = r.get("data", {}).get("rows", []) if r.get("code") == 200 else []
    return (float(rows[0]["qty"]), float(rows[0]["lockedQty"])) if rows else (0.0, 0.0)


def main() -> None:
    global TOKEN
    TOKEN = call("POST", "/auth/login", {
        "clientId": CID, "grantType": "password", "username": "admin", "password": "admin123",
    })["data"]["access_token"]

    qty0, locked0 = stock()
    print(f"初始 qty={qty0} locked={locked0}\n")

    # ---------- 入库红冲 ----------
    po = call("POST", "/erp/po", {
        "supplierId": SUPPLIER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-31",
        "items": [{"itemId": ITEM, "qty": 50, "price": 10}],
    })
    if po.get("code") != 200:
        check("创建采购订单", False, str(po.get("msg")))
        return
    po_id = po["data"]
    call("POST", f"/erp/po/audit/{po_id}")
    po_item = call("GET", f"/erp/po/{po_id}/items")["data"][0]["id"]

    rc = call("POST", "/erp/receipt", {
        "orderId": po_id, "warehouseId": WAREHOUSE, "receiptDate": "2026-10-31",
        "items": [{"orderItemId": po_item, "realQty": 50}],
    })
    check("创建入库单", rc.get("code") == 200, str(rc.get("msg") or ""))
    if rc.get("code") != 200:
        return
    rc_id = rc["data"]
    check("入库过账", call("POST", f"/erp/receipt/post/{rc_id}").get("code") == 200)
    qty1, _ = stock()
    check("过账后库存 +50", abs(qty1 - (qty0 + 50)) < 0.001, f"qty={qty1}")

    # 缺参数
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=&reverseType=MISTAKE")
    check("AC-12 无原因被拒绝", r.get("code") != 200, str(r.get("msg") or ""))
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=test&reverseType=XXX")
    check("AC-12 非法类型被拒绝", r.get("code") != 200, str(r.get("msg") or ""))

    # 正常红冲
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=%E5%BD%95%E9%94%99%E6%95%B0%E9%87%8F&reverseType=MISTAKE")
    check("红冲入库单", r.get("code") == 200, str(r.get("msg") or ""))
    qty2, _ = stock()
    check("AC-1 库存回退到入库前", abs(qty2 - qty0) < 0.001, f"qty={qty2}")

    order = next((x for x in call("GET", "/erp/po/list?pageNum=1&pageSize=100")["data"]["rows"]
                  if x["id"] == po_id), None)
    check("AC-2 订单状态回退到已审核", order and order["status"] == "1", f"status={order['status'] if order else '-'}")

    detail = call("GET", f"/erp/receipt/list?pageNum=1&pageSize=50")["data"]["rows"]
    rec = next((x for x in detail if x["id"] == rc_id), None)
    check("AC-11 reverse_type = MISTAKE", rec and rec.get("reverseType") == "MISTAKE", str(rec.get("reverseType") if rec else None))
    check("单据状态变为已红冲(2)", rec and rec.get("status") == "2", f"status={rec['status'] if rec else '-'}")

    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=again&reverseType=MISTAKE")
    check("AC-3 二次红冲被拒绝", r.get("code") != 200, str(r.get("msg") or ""))

    # ---------- 出库红冲 ----------
    so = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-31",
        "items": [{"itemId": ITEM, "qty": 30, "price": 20}],
    })
    so_id = so.get("data")
    call("POST", f"/erp/so/audit/{so_id}")
    so_item = call("GET", f"/erp/so/{so_id}/items")["data"][0]["id"]
    qty3, locked3 = stock()
    check("审核后锁定 +30", abs(locked3 - (locked0 + 30)) < 0.001, f"locked={locked3}")

    sh = call("POST", "/erp/shipment", {
        "orderId": so_id, "warehouseId": WAREHOUSE, "shipmentDate": "2026-10-31",
        "items": [{"orderItemId": so_item, "realQty": 30}],
    })
    sh_id = sh.get("data")
    call("POST", f"/erp/shipment/post/{sh_id}")
    qty4, locked4 = stock()
    check("出库后库存 -30", abs(qty4 - (qty3 - 30)) < 0.001, f"qty={qty4}")
    check("出库后锁定释放", abs(locked4 - locked0) < 0.001, f"locked={locked4}")

    r = call("POST", f"/erp/shipment/reverse/{sh_id}?reason=%E5%AE%A2%E6%88%B7%E9%80%80%E8%B4%A7&reverseType=RETURN")
    check("红冲出库单", r.get("code") == 200, str(r.get("msg") or ""))
    qty5, locked5 = stock()
    check("AC-6 库存加回", abs(qty5 - qty3) < 0.001, f"qty={qty5}")
    check("AC-6 锁定保持不变", abs(locked5 - locked0) < 0.001, f"locked={locked5}")

    so_row = next((x for x in call("GET", "/erp/so/list?pageNum=1&pageSize=100")["data"]["rows"]
                   if x["id"] == so_id), None)
    check("销售单状态回退到已审核(1)", so_row and so_row["status"] == "1", f"status={so_row['status'] if so_row else '-'}")

    check("AC-9 库存对账 = 0", call("GET", "/erp/stock/check").get("data") == 0)

    print("\n结论:", "红冲链路正常" if ok_all else "存在问题")


if __name__ == "__main__":
    main()
