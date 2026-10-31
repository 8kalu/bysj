# -*- coding: utf-8 -*-
"""出库并发：两张出库单同时过账同一订单行，必须只有一张成功，且账实一致。

验证点是过账事务里的两层行锁：
  1. 先锁订单头（selectByIdForUpdate）
  2. 再锁订单行（selectByIdForUpdate），校验「实发 <= 待发」
没有这两层，两个请求都会读到 remain=100 然后各扣一次，库存变负数。
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000012
WAREHOUSE = 2000001
CUSTOMER = 8000001
TOKEN = ""


def call(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CID}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}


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
    print(f"初始库存 qty={qty0} locked={locked0}")

    # 建单 + 审核（锁定 100）
    so = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-19",
        "items": [{"itemId": ITEM, "qty": 100, "price": 5}],
    })
    if so.get("code") != 200:
        print("建单失败:", so)
        return
    so_id = so["data"]
    call("POST", f"/erp/so/audit/{so_id}")
    oi = call("GET", f"/erp/so/{so_id}/items")["data"][0]["id"]
    _, locked1 = stock()
    print(f"审核后 locked={locked1}（期望 {locked0 + 100}）")

    # 两张出库单，各自都要发满 100
    drafts = []
    for i in range(2):
        r = call("POST", "/erp/shipment", {
            "orderId": so_id, "warehouseId": WAREHOUSE, "shipmentDate": "2026-10-20",
            "items": [{"orderItemId": oi, "realQty": 100}],
        })
        drafts.append(r.get("data"))
        print(f"出库单{i + 1} 创建: code={r.get('code')} id={r.get('data')}")
    if None in drafts:
        return

    # 同时过账
    results: list[tuple[int, dict]] = []
    lock = threading.Lock()

    def post(idx: int) -> None:
        r = call("POST", f"/erp/shipment/post/{drafts[idx]}")
        with lock:
            results.append((idx, r))

    threads = [threading.Thread(target=post, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    success = [r for _, r in results if r.get("code") == 200]
    failed = [r for _, r in results if r.get("code") != 200]
    for idx, r in sorted(results):
        print(f"  出库单{idx + 1}: code={r.get('code')} msg={r.get('msg', '')}")

    qty2, locked2 = stock()
    order = next((x for x in call("GET", "/erp/so/list?pageNum=1&pageSize=50")["data"]["rows"]
                  if x["id"] == so_id), None)

    checks = [
        ("恰好一张过账成功", len(success) == 1 and len(failed) == 1),
        ("库存只扣一次", abs(qty2 - (qty0 - 100)) < 0.001),
        ("锁定全部释放", abs(locked2 - locked0) < 0.001),
        ("订单状态 = 3", order and order["status"] == "3"),
        ("库存对账 = 0", call("GET", "/erp/stock/check").get("data") == 0),
        ("库存不为负", qty2 >= 0),
    ]
    ok = True
    for title, passed in checks:
        print(f"[{'OK ' if passed else 'FAIL'}] {title}")
        ok &= passed

    print(f"\n最终 qty={qty2} locked={locked2}")
    print("结论:", "出库并发控制正常" if ok else "存在并发问题")


if __name__ == "__main__":
    main()
