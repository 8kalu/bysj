# -*- coding: utf-8 -*-
"""销售出库全链路验证：审核占库存 → 部分出库 → 全部出库 → 状态与对账。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000001
WAREHOUSE = 2000001
CUSTOMER = 8000001
TOKEN = ""


def call(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CLIENT_ID}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}


def stock() -> tuple[float, float]:
    r = call("GET", f"/erp/stock/list?pageNum=1&pageSize=5&itemId={ITEM}&warehouseId={WAREHOUSE}")
    rows = r.get("data", {}).get("rows", []) if r.get("code") == 200 else []
    if not rows:
        return 0.0, 0.0
    return float(rows[0]["qty"]), float(rows[0]["lockedQty"])


def step(title: str, ok: bool, detail: str = "") -> bool:
    print(f"[{'OK ' if ok else 'FAIL'}] {title}" + (f"  {detail}" if detail else ""))
    return ok


def main() -> None:
    global TOKEN
    r = call("POST", "/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    })
    TOKEN = r["data"]["access_token"]

    qty0, locked0 = stock()
    print(f"初始库存 qty={qty0} locked={locked0}\n")
    ok = True

    # 1. 建单 + 审核
    r = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE,
        "currency": "CNY", "exchangeRate": 1,
        "orderDate": "2026-10-19", "expectDate": "2026-10-25",
        "remark": "出库链路测试",
        "items": [{"itemId": ITEM, "qty": 100, "price": 3}],
    })
    ok &= step("创建销售订单", r.get("code") == 200, str(r.get("msg") or ""))
    if r.get("code") != 200:
        return
    so_id = r["data"]
    items = call("GET", f"/erp/so/{so_id}/items")["data"]
    oi = items[0]["id"]

    ok &= step("审核订单", call("POST", f"/erp/so/audit/{so_id}").get("code") == 200)
    _, locked1 = stock()
    ok &= step("锁定 +100", abs(locked1 - (locked0 + 100)) < 0.001, f"locked={locked1}")

    # 2. 部分出库 40
    r = call("POST", "/erp/shipment", {
        "orderId": so_id, "warehouseId": WAREHOUSE, "shipmentDate": "2026-10-20",
        "trackingNo": "SF1234567890", "logisticsChannel": "顺丰",
        "items": [{"orderItemId": oi, "realQty": 40}],
    })
    ok &= step("创建出库单（40）", r.get("code") == 200, str(r.get("msg") or ""))
    if r.get("code") != 200:
        return
    sh1 = r["data"]
    ok &= step("过账", call("POST", f"/erp/shipment/post/{sh1}").get("code") == 200)

    qty1, locked2 = stock()
    ok &= step("物理库存 -40", abs(qty1 - (qty0 - 40)) < 0.001, f"qty={qty1}")
    ok &= step("锁定量 -40", abs(locked2 - (locked0 + 60)) < 0.001, f"locked={locked2}")

    row = next((x for x in call("GET", "/erp/so/list?pageNum=1&pageSize=50")["data"]["rows"]
                if x["id"] == so_id), None)
    ok &= step("订单状态 = 2 部分发货", row and row["status"] == "2", f"status={row['status'] if row else '-'}")

    # 3. 重复过账
    ok &= step("重复过账被拒绝", call("POST", f"/erp/shipment/post/{sh1}").get("code") != 200)

    # 4. 剩余 60 全部出库
    r = call("POST", "/erp/shipment", {
        "orderId": so_id, "warehouseId": WAREHOUSE, "shipmentDate": "2026-10-21",
        "items": [{"orderItemId": oi, "realQty": 60}],
    })
    ok &= step("创建出库单（60）", r.get("code") == 200, str(r.get("msg") or ""))
    sh2 = r.get("data")
    ok &= step("过账", call("POST", f"/erp/shipment/post/{sh2}").get("code") == 200)

    qty2, locked3 = stock()
    ok &= step("库存累计 -100", abs(qty2 - (qty0 - 100)) < 0.001, f"qty={qty2}")
    ok &= step("锁定全部释放", abs(locked3 - locked0) < 0.001, f"locked={locked3}")

    row = next((x for x in call("GET", "/erp/so/list?pageNum=1&pageSize=50")["data"]["rows"]
                if x["id"] == so_id), None)
    ok &= step("订单状态 = 3 全部发货", row and row["status"] == "3", f"status={row['status'] if row else '-'}")

    # 5. 超发被拒
    r = call("POST", "/erp/shipment", {
        "orderId": so_id, "warehouseId": WAREHOUSE, "shipmentDate": "2026-10-22",
        "items": [{"orderItemId": oi, "realQty": 1}],
    })
    ok &= step("已发完不允许再建出库单", r.get("code") != 200, str(r.get("msg") or ""))

    # 6. 仓库不一致被拒（另开一单验证）
    r = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-19",
        "currency": "CNY", "exchangeRate": 1,
        "items": [{"itemId": ITEM, "qty": 5, "price": 3}],
    })
    so2 = r.get("data")
    call("POST", f"/erp/so/audit/{so2}")
    items2 = call("GET", f"/erp/so/{so2}/items")["data"]
    r = call("POST", "/erp/shipment", {
        "orderId": so2, "warehouseId": 2000002, "shipmentDate": "2026-10-22",
        "items": [{"orderItemId": items2[0]["id"], "realQty": 5}],
    })
    ok &= step("不同仓库发货被拒", r.get("code") != 200, str(r.get("msg") or ""))

    # 7. 对账
    ok &= step("库存对账 = 0", call("GET", "/erp/stock/check").get("data") == 0)

    print("\n结论:", "销售出库链路正常" if ok else "存在问题")


if __name__ == "__main__":
    main()
