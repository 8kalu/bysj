# -*- coding: utf-8 -*-
"""销售订单 + 库存预留验证：建单 → 审核占用 → 关闭释放。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000005          # 种子库存 = 100 + 5*3 = 115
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
        with urllib.request.urlopen(req, timeout=25) as r:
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
    print(f"初始库存: qty={qty0} locked={locked0} available={qty0 - locked0}\n")
    ok = True

    # 1. 建单
    r = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE,
        "currency": "CNY", "exchangeRate": 1,
        "orderDate": "2026-10-18", "expectDate": "2026-10-25",
        "platformOrderNo": "AMZ-112-8899001",
        "remark": "销售订单测试",
        "items": [{"itemId": ITEM, "qty": 10, "price": 5.0}],
    })
    ok &= step("创建销售订单", r.get("code") == 200, str(r.get("msg") or r.get("data")))
    if r.get("code") != 200:
        return
    so_id = r["data"]

    qty1, locked1 = stock()
    ok &= step("草稿阶段不占库存", abs(locked1 - locked0) < 0.001, f"locked={locked1}")

    # 2. 审核
    r = call("POST", f"/erp/so/audit/{so_id}")
    ok &= step("审核订单", r.get("code") == 200, str(r.get("msg") or ""))

    qty2, locked2 = stock()
    ok &= step("审核后锁定 +10", abs(locked2 - (locked1 + 10)) < 0.001, f"locked={locked2}")
    ok &= step("物理库存不变", abs(qty2 - qty1) < 0.001, f"qty={qty2}")

    # 3. 重复审核
    r = call("POST", f"/erp/so/audit/{so_id}")
    ok &= step("重复审核被拒绝", r.get("code") != 200, str(r.get("msg") or ""))

    # 4. 超量下单：可用不足时审核应失败
    available = qty2 - locked2
    r = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE,
        "currency": "CNY", "exchangeRate": 1,
        "orderDate": "2026-10-18",
        "items": [{"itemId": ITEM, "qty": available + 50, "price": 5.0}],
    })
    big_id = r.get("data")
    r = call("POST", f"/erp/so/audit/{big_id}")
    ok &= step("可用量不足时审核失败", r.get("code") != 200, str(r.get("msg") or ""))
    qty3, locked3 = stock()
    ok &= step("失败后锁定量不变", abs(locked3 - locked2) < 0.001, f"locked={locked3}")

    # 5. 关闭订单，释放预留
    r = call("POST", f"/erp/so/close/{so_id}")
    ok &= step("关闭订单", r.get("code") == 200, str(r.get("msg") or ""))

    qty4, locked4 = stock()
    ok &= step("关闭后锁定释放回原值", abs(locked4 - locked0) < 0.001, f"locked={locked4}")
    ok &= step("物理库存仍不变", abs(qty4 - qty0) < 0.001, f"qty={qty4}")

    # 6. 订单状态
    r = call("GET", f"/erp/so/list?pageNum=1&pageSize=50")
    row = next((x for x in r["data"]["rows"] if x["id"] == so_id), None)
    ok &= step("订单状态 = 4 已关闭", row and row["status"] == "4", f"status={row['status'] if row else '-'}")

    # 7. 库存对账仍为 0
    r = call("GET", "/erp/stock/check")
    ok &= step("库存对账 = 0", r.get("data") == 0, f"mismatch={r.get('data')}")

    print("\n结论:", "销售订单与库存预留正常" if ok else "存在问题")


if __name__ == "__main__":
    main()
