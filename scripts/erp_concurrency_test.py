# -*- coding: utf-8 -*-
"""并发过账验证：两层行锁是否真的挡住了超收与重复过账。"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
ITEM_ID = 1000001
TOKEN = ""


def call(method: str, path: str, body=None, token: str | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CLIENT_ID}
    tok = token or TOKEN
    if tok:
        headers["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}
    except Exception as e:  # noqa: BLE001
        return {"code": -1, "msg": str(e)}


def login() -> str:
    r = call("POST", "/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    })
    return r["data"]["access_token"]


def stock_of(item_id: int) -> float:
    r = call("GET", f"/erp/stock/list?pageNum=1&pageSize=5&itemId={item_id}")
    rows = r.get("data", {}).get("rows", []) if r.get("code") == 200 else []
    total = 0.0
    for row in rows:
        total += float(row["qty"])
    return total


def new_order(tag: str, qty: float) -> tuple[int, int]:
    r = call("POST", "/erp/po", {
        "supplierId": 3000001, "orderDate": "2026-10-18", "expectDate": "2026-10-30",
        "currency": "CNY", "exchangeRate": 1,
        "remark": f"并发测试-{tag}",
        "items": [{"itemId": ITEM_ID, "qty": qty, "price": 1.0}],
    })
    order_id = r["data"]
    items = call("GET", f"/erp/po/{order_id}/items")["data"]
    call("POST", f"/erp/po/audit/{order_id}")
    return order_id, items[0]["id"]


def new_receipt(order_id: int, order_item_id: int, qty: float) -> int:
    r = call("POST", "/erp/receipt", {
        "orderId": order_id, "warehouseId": 2000002, "receiptDate": "2026-10-20",
        "items": [{"orderItemId": order_item_id, "realQty": qty}],
    })
    return r["data"]


def post_concurrently(receipt_ids: list[int]) -> list[dict]:
    barrier = threading.Barrier(len(receipt_ids))
    results: list[dict] = [None] * len(receipt_ids)  # type: ignore[list-item]

    def worker(idx: int, rid: int) -> None:
        barrier.wait()
        results[idx] = call("POST", f"/erp/receipt/post/{rid}")

    threads = [threading.Thread(target=worker, args=(i, rid)) for i, rid in enumerate(receipt_ids)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def main() -> None:
    global TOKEN
    TOKEN = login()

    ok = True

    # ---------- 场景一：两张入库单同时抢同一订单行的 100 件 ----------
    print("=== 场景一：两张入库单并发过账（各 100，订单只有 100）===")
    before = stock_of(ITEM_ID)
    order_id, item_id = new_order("A", 100)
    r1 = new_receipt(order_id, item_id, 100)
    r2 = new_receipt(order_id, item_id, 100)
    print(f"订单 {order_id}，入库单 {r1} / {r2}，入库前库存 {before}")

    results = post_concurrently([r1, r2])
    success = [r for r in results if r.get("code") == 200]
    fail = [r for r in results if r.get("code") != 200]
    print(f"成功 {len(success)} 个，失败 {len(fail)} 个")
    for f in fail:
        print("   拒绝原因:", f.get("msg"))

    cond1 = len(success) == 1
    print(f"[{'OK ' if cond1 else 'FAIL'}] 恰好一单成功")
    ok &= cond1

    items = call("GET", f"/erp/po/{order_id}/items")["data"]
    received = float(items[0]["receivedQty"])
    cond2 = abs(received - 100) < 0.001
    print(f"[{'OK ' if cond2 else 'FAIL'}] 已入库数量 = {received}（期望 100，不能是 200）")
    ok &= cond2

    after = stock_of(ITEM_ID)
    delta = after - before
    cond3 = abs(delta - 100) < 0.001
    print(f"[{'OK ' if cond3 else 'FAIL'}] 库存只增加 {delta}（期望 100，不能是 200）")
    ok &= cond3

    # ---------- 场景二：同一张入库单并发过账两次 ----------
    print("\n=== 场景二：同一张入库单并发过账两次 ===")
    before2 = stock_of(ITEM_ID)
    order2, item2 = new_order("B", 50)
    rid = new_receipt(order2, item2, 50)

    results2 = post_concurrently([rid, rid])
    success2 = [r for r in results2 if r.get("code") == 200]
    print(f"成功 {len(success2)} 个")
    for r in results2:
        if r.get("code") != 200:
            print("   拒绝原因:", r.get("msg"))
    cond4 = len(success2) == 1
    print(f"[{'OK ' if cond4 else 'FAIL'}] 同一入库单只过账一次（幂等）")
    ok &= cond4

    delta2 = stock_of(ITEM_ID) - before2
    cond5 = abs(delta2 - 50) < 0.001
    print(f"[{'OK ' if cond5 else 'FAIL'}] 库存只增加 {delta2}（期望 50）")
    ok &= cond5

    # ---------- 全局对账 ----------
    check = call("GET", "/erp/stock/check")
    mismatch = check.get("data")
    cond6 = mismatch == 0
    print(f"\n[{'OK ' if cond6 else 'FAIL'}] 库存对账不一致记录 = {mismatch}（期望 0）")
    ok &= cond6

    print("\n结论:", "并发控制有效" if ok else "存在并发缺陷")


if __name__ == "__main__":
    main()
