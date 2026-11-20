# -*- coding: utf-8 -*-
"""M2-03 单据红冲验收：AC-1~AC-9、AC-11、AC-12。

覆盖：AC-1 库存回退 / AC-2 订单状态 / AC-3 二次红冲 / AC-4 草稿拒绝 /
AC-5 可用量为负整单拒绝 / AC-6 出库红冲 / AC-7 反向流水 / AC-9 对账 /
AC-10 无单红冲 / AC-11 原因分类 / AC-12 原因必填。
AC-8（无权限 403）在 erp_permission_test.py#check_reverse_permission。
AC-10（无单收发货红冲）2026-11-11 在 M2-04 落地后补测收口 —— 见 docs/sdd/specs/M2-04-无单收发货/。

前置：Redis + 后端 8080 已启动，且 data/sql/erp_reverse_menu.sql 已执行。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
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


def q(s: str) -> str:
    """URL 编码中文原因，避免在脚本里手写百分号串。"""
    return urllib.parse.quote(s, safe="")


def reject_cases() -> None:
    """AC-5：入库后又把可用量锁满，此时红冲入库单会使 qty < locked_qty，整单必须拒绝。

    场景收尾：关闭销售订单释放锁定 → 再红冲入库单 → 库存回到初始值，保证对账仍为 0。
    """
    q0, l0 = stock()
    print(f"\n--- AC-5 可用量校验（初始 qty={q0} locked={l0}）---")

    po = call("POST", "/erp/po", {
        "supplierId": SUPPLIER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-31",
        "currency": "CNY", "exchangeRate": 1,
        "items": [{"itemId": ITEM, "qty": 20, "price": 10}],
    })
    if po.get("code") != 200:
        check("AC-5 构造采购订单", False, str(po.get("msg")))
        return
    po_id = po["data"]
    call("POST", f"/erp/po/audit/{po_id}")
    po_item = call("GET", f"/erp/po/{po_id}/items")["data"][0]["id"]
    rc = call("POST", "/erp/receipt", {
        "orderId": po_id, "warehouseId": WAREHOUSE, "receiptDate": "2026-10-31",
        "items": [{"orderItemId": po_item, "realQty": 20}],
    })
    rc_id = rc.get("data")
    if not rc_id:
        check("AC-5 构造入库单", False, str(rc.get("msg")))
        return
    call("POST", f"/erp/receipt/post/{rc_id}")

    q1, l1 = stock()
    avail = q1 - l1
    if avail <= 0:
        check("AC-5 前置：存在可用量可锁", False, f"qty={q1} locked={l1}")
        return

    # 销售订单审核会锁定「当前全部可用量」，此时物理库存 qty > locked_qty
    so = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-31",
        "currency": "CNY", "exchangeRate": 1,
        "items": [{"itemId": ITEM, "qty": avail, "price": 20}],
    })
    so_id = so.get("data")
    audited = call("POST", f"/erp/so/audit/{so_id}")
    if not so_id or audited.get("code") != 200:
        check("AC-5 构造销售订单并审核", False, str(audited.get("msg") or so.get("msg")))
        return
    q2, l2 = stock()
    # 销售订单把可用量锁满后 qty == locked_qty；此时红冲 20 必然使 qty < locked，触发整单拒绝
    check("AC-5 前置：红冲后必然 qty < locked", l2 > l1 and (q2 - 20) < l2, f"qty={q2} locked={l2} 红冲后 qty={q2 - 20}")

    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason={q('可用量不足测试')}&reverseType=MISTAKE")
    check("AC-5 红冲导致可用量为负被拒绝", r.get("code") != 200, str(r.get("msg") or ""))
    q3, l3 = stock()
    check("AC-5 被拒后库存无变化", abs(q3 - q2) < 0.001 and abs(l3 - l2) < 0.001, f"qty={q3} locked={l3}")

    # 清理：释放锁定后再红冲，库存回到本场景开始前
    call("POST", f"/erp/so/close/{so_id}")
    r2 = call("POST", f"/erp/receipt/reverse/{rc_id}?reason={q('清理测试数据')}&reverseType=MISTAKE")
    check("AC-5 清理：解除锁定后可正常红冲", r2.get("code") == 200, str(r2.get("msg") or ""))
    q4, l4 = stock()
    check("AC-5 清理后库存回到初始", abs(q4 - q0) < 0.001 and abs(l4 - l0) < 0.001, f"qty={q4} locked={l4}")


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
        "currency": "CNY", "exchangeRate": 1,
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

    # AC-4：草稿状态不允许红冲
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason={q('草稿误操作')}&reverseType=MISTAKE")
    check("AC-4 草稿状态红冲被拒绝", r.get("code") != 200, str(r.get("msg") or ""))

    check("入库过账", call("POST", f"/erp/receipt/post/{rc_id}").get("code") == 200)
    qty1, _ = stock()
    check("过账后库存 +50", abs(qty1 - (qty0 + 50)) < 0.001, f"qty={qty1}")

    # 缺参数
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=&reverseType=MISTAKE")
    check("AC-12 无原因被拒绝", r.get("code") != 200, str(r.get("msg") or ""))
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=test&reverseType=XXX")
    check("AC-12 非法类型被拒绝", r.get("code") != 200, str(r.get("msg") or ""))

    # 正常红冲
    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason={q('录错数量')}&reverseType=MISTAKE")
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

    # AC-7：反向流水的类型与单号
    rc_no = str(rec.get("receiptNo")) if rec else ""
    log = call("GET", f"/erp/stock/log/list?bizType=PURCHASE_REVERSE&bizNo={q(rc_no)}&pageNum=1&pageSize=10")
    log_rows = log.get("data", {}).get("rows", []) if log.get("code") == 200 else []
    check("AC-7 存在 PURCHASE_REVERSE 流水且单号一致",
          any(x.get("bizType") == "PURCHASE_REVERSE" and x.get("bizNo") == rc_no for x in log_rows),
          f"命中 {len(log_rows)} 条, bizNo={rc_no}")

    r = call("POST", f"/erp/receipt/reverse/{rc_id}?reason=again&reverseType=MISTAKE")
    check("AC-3 二次红冲被拒绝", r.get("code") != 200, str(r.get("msg") or ""))
    check("AC-3 提示语包含「已红冲」", "已红冲" in str(r.get("msg") or ""), str(r.get("msg") or ""))

    # ---------- 出库红冲 ----------
    so = call("POST", "/erp/so", {
        "customerId": CUSTOMER, "warehouseId": WAREHOUSE, "orderDate": "2026-10-31",
        "currency": "CNY", "exchangeRate": 1,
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

    r = call("POST", f"/erp/shipment/reverse/{sh_id}?reason={q('客户退货')}&reverseType=RETURN")
    check("红冲出库单", r.get("code") == 200, str(r.get("msg") or ""))
    qty5, locked5 = stock()
    check("AC-6 库存加回", abs(qty5 - qty3) < 0.001, f"qty={qty5}")
    check("AC-6 锁定保持不变", abs(locked5 - locked0) < 0.001, f"locked={locked5}")

    so_row = next((x for x in call("GET", "/erp/so/list?pageNum=1&pageSize=100")["data"]["rows"]
                   if x["id"] == so_id), None)
    check("销售单状态回退到已审核(1)", so_row and so_row["status"] == "1", f"status={so_row['status'] if so_row else '-'}")

    check("AC-9 库存对账 = 0", call("GET", "/erp/stock/check").get("data") == 0)

    # AC-5 单独构造场景（会自行清理数据）
    reject_cases()
    check("AC-9 全场景结束后对账仍为 0", call("GET", "/erp/stock/check").get("data") == 0)

    # ---------- AC-10 无单收发货红冲（M2-04 落地后收口）----------
    print("\n--- AC-10 无单入库红冲 ---")
    q6, l6 = stock()
    unr = call("POST", "/erp/receipt/unordered", {
        "warehouseId": WAREHOUSE, "receiptDate": "2026-11-11",
        "remark": "M2-03 AC-10 无单红冲用例",
        "items": [{"itemId": ITEM, "qty": 7}],
    })
    unr_id = unr.get("data")
    check("AC-10 无单入库单创建成功", unr.get("code") == 200 and unr_id is not None, str(unr.get("msg") or ""))
    check("AC-10 无单草稿不动库存", abs(stock()[0] - q6) < 0.001, f"qty={stock()[0]}")
    check("AC-10 无单入库过账成功", call("POST", f"/erp/receipt/post/{unr_id}").get("code") == 200)
    q7, _ = stock()
    check("AC-10 无单入库过账后库存 +7", abs(q7 - (q6 + 7)) < 0.001, f"qty={q7}")
    r10 = call("POST", f"/erp/receipt/reverse/{unr_id}?reason={q('无单录错')}&reverseType=MISTAKE")
    check("AC-10 无单入库红冲成功", r10.get("code") == 200, str(r10.get("msg") or ""))
    q8, l8 = stock()
    check("AC-10 库存回退到无单过账前", abs(q8 - q6) < 0.001, f"qty={q8}")
    check("AC-10 锁定量保持不变", abs(l8 - l6) < 0.001, f"locked={l8}")
    rows10 = call("GET", "/erp/receipt/list?pageNum=1&pageSize=100")["data"]["rows"]
    rec10 = next((x for x in rows10 if str(x["id"]) == str(unr_id)), None)
    check("AC-10 单据 orderId 为空且状态已红冲(2)",
          rec10 is not None and rec10.get("orderId") is None and rec10.get("status") == "2",
          f"orderId={rec10.get('orderId') if rec10 else '-'} status={rec10.get('status') if rec10 else '-'}")
    no10 = str(rec10.get("receiptNo")) if rec10 else ""
    lg10 = call("GET", f"/erp/stock/log/list?bizType=PURCHASE_REVERSE&bizNo={q(no10)}&pageNum=1&pageSize=10")
    lg10_rows = lg10.get("data", {}).get("rows", []) if lg10.get("code") == 200 else []
    check("AC-10 存在 PURCHASE_REVERSE 流水且单号一致",
          any(x.get("bizType") == "PURCHASE_REVERSE" and x.get("bizNo") == no10 for x in lg10_rows),
          f"命中 {len(lg10_rows)} 条, bizNo={no10}")
    check("AC-10 二次红冲被拒绝",
          call("POST", f"/erp/receipt/reverse/{unr_id}?reason=again&reverseType=MISTAKE").get("code") != 200)
    check("AC-9 无单场景结束后对账仍为 0", call("GET", "/erp/stock/check").get("data") == 0)

    print("\n结论:", "红冲链路正常" if ok_all else "存在问题")


if __name__ == "__main__":
    main()
