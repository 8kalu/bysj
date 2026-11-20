# -*- coding: utf-8 -*-
"""出库并发：两张出库单同时过账同一订单行，必须只有一张成功，且账实一致。

验证点是过账事务里的两层行锁：
  1. 先锁订单头（selectByIdForUpdate）
  2. 再锁订单行（selectByIdForUpdate），校验「实发 <= 待发」
没有这两层，两个请求都会读到 remain=100 然后各扣一次，库存变负数。
"""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM = 1000012
WAREHOUSE = 2000001
CUSTOMER = 8000001
SUPPLIER = 3000001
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


def restock(qty: int) -> bool:
    """库存被前序回归耗尽时用正规采购入库链路补货。

    不直接 UPDATE inv_stock：那样会破坏 inv_stock_log 汇总，/erp/stock/check 立刻不为 0。
    """
    po = call("POST", "/erp/po", {
        "supplierId": SUPPLIER, "orderDate": "2026-10-19",
        "currency": "CNY", "exchangeRate": 1,
        "items": [{"itemId": ITEM, "qty": qty, "price": 1}],
    })
    if po.get("code") != 200:
        return False
    po_id = po["data"]
    items = call("GET", f"/erp/po/{po_id}/items")
    if items.get("code") != 200 or not items.get("data"):
        return False
    oi = items["data"][0]["id"]
    if call("POST", f"/erp/po/audit/{po_id}").get("code") != 200:
        return False
    rc = call("POST", "/erp/receipt", {
        "orderId": po_id, "warehouseId": WAREHOUSE, "receiptDate": "2026-10-19",
        "items": [{"orderItemId": oi, "realQty": qty}],
    })
    rc_id = rc.get("data")
    if rc_id is None:
        return False
    return call("POST", f"/erp/receipt/post/{rc_id}").get("code") == 200


def main() -> int:
    global TOKEN
    TOKEN = call("POST", "/auth/login", {
        "clientId": CID, "grantType": "password", "username": "admin", "password": "admin123",
    })["data"]["access_token"]

    qty0, locked0 = stock()
    # 并发验证只关心「同一行被抢两次」，数量取当前可用量即可；
    # 旧版固定 100，前序回归消耗库存后会静默 return（exit=0 假绿），2026-11-10 修正。
    available = qty0 - locked0
    if available < 2:
        # 库存被前序回归耗尽属于测试环境状态，不是业务缺陷。
        # 用正规采购入库链路补货（不直接改库，保证 /erp/stock/check 仍为 0），让脚本可反复运行。
        print(f"可用量 {available}，自动补货 100（正规采购入库链路）")
        if not restock(100):
            print("[FAIL] 自动补货失败，无法执行并发用例")
            return 1
        qty0, locked0 = stock()
        available = qty0 - locked0
        if available < 2:
            print(f"[FAIL] 补货后可用量仍不足（{available}）")
            return 1
    qty = int(available)
    print(f"初始库存 qty={qty0} locked={locked0}，本轮出库数量={qty}")

    # 建单 + 审核（锁定 qty）
    so = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-19",
        "currency": "CNY", "exchangeRate": 1,
        "items": [{"itemId": ITEM, "qty": qty, "price": 5}],
    })
    if so.get("code") != 200:
        print("[FAIL] 建单失败:", so)
        return 1
    so_id = so["data"]
    audited = call("POST", f"/erp/so/audit/{so_id}")
    if audited.get("code") != 200:
        print("[FAIL] 审核失败:", audited)
        return 1
    oi = call("GET", f"/erp/so/{so_id}/items")["data"][0]["id"]
    _, locked1 = stock()
    print(f"审核后 locked={locked1}（期望 {locked0 + qty}）")

    # 两张出库单，各自都要发满 qty
    drafts = []
    for i in range(2):
        r = call("POST", "/erp/shipment", {
            "orderId": so_id, "warehouseId": WAREHOUSE, "shipmentDate": "2026-10-20",
            "items": [{"orderItemId": oi, "realQty": qty}],
        })
        drafts.append(r.get("data"))
        print(f"出库单{i + 1} 创建: code={r.get('code')} id={r.get('data')}")
    if None in drafts:
        print("[FAIL] 出库单创建失败，无法执行并发过账")
        return 1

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
        ("库存只扣一次", abs(qty2 - (qty0 - qty)) < 0.001),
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
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
