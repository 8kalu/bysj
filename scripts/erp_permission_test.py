# -*- coding: utf-8 -*-
"""数据权限验证：同一列表接口，三个角色看到不同结果。

另含 M2-03 的 AC-8：无 erp:receipt:reverse 权限的账号调用红冲接口应被 403 拦截。
前置：Redis + 后端 8080 已启动，且 data/sql/erp_reverse_menu.sql 已执行
（该脚本按 spec §8 撤销 test / test1 两个测试角色的红冲授权）。
"""
from __future__ import annotations

import json
from decimal import Decimal
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"

USERS = {
    "admin": "admin123",   # 研发部门(103)  超级管理员 data_scope=1 全部
    "test": "666666",      # 市场部门(108)  data_scope=4 本部门及以下
    "test1": "666666",     # 长沙分公司(102) data_scope=5 仅本人
}


def call(method: str, path: str, body=None, token: str | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CLIENT_ID}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}


def login(name: str) -> str | None:
    r = call("POST", "/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": name, "password": USERS[name],
    })
    if r.get("code") != 200:
        print(f"[FAIL] 登录 {name}: {r.get('msg')}")
        return None
    return r["data"]["access_token"]


def create_order(token: str, remark: str) -> int | None:
    r = call("POST", "/erp/po", {
        "supplierId": 3000001,
        "currency": "CNY", "exchangeRate": 1,
        "orderDate": "2026-10-18",
        "expectDate": "2026-10-30",
        "remark": remark,
        "items": [{"itemId": 1000001, "qty": 10, "price": 1.5}],
    }, token)
    if r.get("code") != 200:
        print(f"[FAIL] 建单 {remark}: {r.get('msg')}")
        return None
    return r["data"]


def list_orders(token: str) -> list[dict]:
    r = call("GET", "/erp/po/list?pageNum=1&pageSize=100", None, token)
    if r.get("code") != 200:
        print(f"[FAIL] 列表: {r.get('msg')}")
        return []
    return r["data"]["rows"]


def check_reverse_permission(tokens: dict) -> bool:
    """AC-8：无 erp:receipt:reverse 权限的账号调红冲接口应被拦截。

    故意用不存在的单据 id=999999999 做对比：
    - 超管通过权限校验，落到业务层，返回「单据不存在」类业务错误；
    - test 账号在权限层就被 401/403 拦下。
    这样能区分「权限拦截」和「接口本身坏了」。
    """
    path = "/erp/receipt/reverse/999999999?reason=test&reverseType=MISTAKE"
    admin = call("POST", path, None, tokens.get("admin"))
    test = call("POST", path, None, tokens.get("test"))
    denied = test.get("code") in (401, 403) or "权限" in str(test.get("msg") or "")
    reached_business = admin.get("code") not in (401, 403)
    ok = bool(denied and reached_business)
    print(f"[{'OK ' if ok else 'FAIL'}] AC-8 无权限账号红冲被拒绝")
    print(f"       admin -> code={admin.get('code')} msg={admin.get('msg')}")
    print(f"       test  -> code={test.get('code')} msg={test.get('msg')}")
    return ok


def check_summary(token: str, visible_ids: set) -> bool:
    summary = call("GET", "/erp/dashboard/summary", None, token)
    data = summary.get("data") or {}
    recent_ids = {row["id"] for row in data.get("recentPo", [])}
    recent_ok = summary.get("code") == 200 and recent_ids <= visible_ids
    print(f"[{'OK ' if recent_ok else 'FAIL'}] 看板最近采购单遵循列表的数据范围")

    approved = call("GET", "/erp/po/list?pageNum=1&pageSize=100&status=1", None, token)
    approved_data = approved.get("data") or {}
    rows = approved_data.get("rows", [])
    amount = call("GET", "/erp/po/approved-amount", None, token)
    amount_data = amount.get("data") or {}
    amount_ok = (approved.get("code") == 200 and amount.get("code") == 200
                 and int(amount_data.get("orderCount", -1)) == int(approved_data.get("total", -2)))
    if amount_ok and len(rows) == int(approved_data["total"]):
        expected = sum((Decimal(str(row["amountBase"])) for row in rows), Decimal(0))
        amount_ok = Decimal(str(amount_data["amountBase"])) == expected
    print(f"[{'OK ' if amount_ok else 'FAIL'}] 已审核采购金额遵循同一数据权限及本位币口径")
    return recent_ok and amount_ok


def main() -> int:
    tokens = {name: login(name) for name in USERS}
    for name, tok in tokens.items():
        print(f"[{'OK ' if tok else 'FAIL'}] 登录 {name}")

    created = {}
    for name, tok in tokens.items():
        if not tok:
            continue
        oid = create_order(tok, f"数据权限测试单-{name}")
        if oid:
            created[name] = oid
            print(f"       {name} 建单 → id={oid}")

    print("\n--- 各角色可见订单数 ---")
    visible = {}
    for name, tok in tokens.items():
        if not tok:
            continue
        rows = list_orders(tok)
        ids = {r["id"] for r in rows}
        visible[name] = ids
        hit = {k: (v in ids) for k, v in created.items()}
        print(f"{name:<7} 共 {len(rows):>3} 条   看得到: {hit}")

    print("\n--- 断言 ---")
    ok = all(tokens.values()) and len(created) == len(USERS)
    for name, ids in visible.items():
        print(f"       {name}")
        ok &= check_summary(tokens[name], ids)
    if visible.get("admin"):
        missing = [k for k, v in created.items() if v not in visible["admin"]]
        print(f"[{'OK ' if not missing else 'FAIL'}] admin 应看到全部，缺失: {missing}")
        ok &= not missing
    if visible.get("test") is not None:
        only_test = created.get("test") in visible["test"]
        leak = created.get("test1") in visible["test"]
        print(f"[{'OK ' if only_test and not leak else 'FAIL'}] test(本部门及以下) 只应看到自己的单")
        ok &= only_test and not leak
    if visible.get("test1") is not None:
        only_t1 = created.get("test1") in visible["test1"]
        leak = created.get("test") in visible["test1"]
        print(f"[{'OK ' if only_t1 and not leak else 'FAIL'}] test1(仅本人) 只应看到自己的单")
        ok &= only_t1 and not leak

    # 越权访问详情
    if tokens.get("test") and created.get("test1"):
        r = call("GET", f"/erp/po/{created['test1']}/items", None, tokens["test"])
        denied = r.get("code") != 200
        print(f"[{'OK ' if denied else 'FAIL'}] test 访问 test1 的订单详情被拒绝: {r.get('msg')}")
        ok &= denied

    # M2-03 AC-8：红冲按钮权限
    print("\n--- 红冲权限（AC-8）---")
    ok &= check_reverse_permission(tokens)

    print("\n结论:", "全部通过" if ok else "存在未通过项")
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
