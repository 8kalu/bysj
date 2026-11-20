# -*- coding: utf-8 -*-
"""M2-3 双币收口守门脚本。

检查三件事：
1. 数据库所有订单 amount_base = total_amount × exchange_rate（容差 0.01）
2. 外币订单不再有 exchange_rate = 1 的未折算脏数据
3. 通过真实 ERP 接口抽样复核列表返回的金额口径（服务未启动时跳过并明确提示）

前置：MySQL 3306（ry-erp）。API 抽样另需 Redis + 后端 8080。
执行迁移：data/sql/fix_exchange_rate.sql（幂等）。
运行：python scripts/erp_currency_check.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "assistant" / "libs"))
import pymysql  # noqa: E402

BASE = "http://127.0.0.1:8080"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
# 显式禁用代理，避免环境里的 HTTP_PROXY 拦截 127.0.0.1（2026-11-10 踩过的坑）
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

ok_all = True


def check(title: str, passed: bool, detail: str = "") -> None:
    global ok_all
    ok_all &= bool(passed)
    print(f"[{'OK ' if passed else 'FAIL'}] {title}" + (f"  {detail}" if detail else ""))


def call(method: str, path: str, body=None, token: str = "") -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CID}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with OPENER.open(req, timeout=20) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}
    except urllib.error.URLError as e:
        return {"code": -1, "msg": str(e.reason)}


def db_check() -> None:
    conn = pymysql.connect(host="127.0.0.1", port=3306, user="ruoyi", password="ruoyi123",
                           database="ry-erp", charset="utf8mb4")
    cur = conn.cursor()
    for tb in ("po_order", "so_order"):
        cur.execute(
            f"SELECT COUNT(*), "
            f"COALESCE(SUM(ABS(amount_base - ROUND(total_amount * exchange_rate, 4)) > 0.01), 0), "
            f"COALESCE(SUM(currency <> 'CNY' AND exchange_rate = 1), 0), "
            f"COALESCE(SUM(currency = 'USD' AND exchange_rate = 7.12), 0) FROM {tb}"
        )
        total, mismatch, flat, fixed = cur.fetchone()
        check(f"{tb} 金额口径一致（amount_base = 原币 × 汇率）", mismatch == 0,
              f"{total} 单，不一致 {mismatch} 单")
        check(f"{tb} 无外币 rate=1 残留", flat == 0, f"残留 {flat} 单")
        check(f"{tb} 历史修正已生效（USD rate=7.12）", fixed > 0, f"{fixed} 单")
    conn.close()


def api_check() -> None:
    r = call("POST", "/auth/login", {
        "clientId": CID, "grantType": "password", "username": "admin", "password": "admin123",
    })
    if r.get("code") != 200:
        print(f"\n[SKIP] 后端未就绪，API 抽样跳过：{r.get('msg')}")
        print("       启动 Redis + 后端 8080 后重跑本脚本即可补齐 API 复核。")
        return
    token = r["data"]["access_token"]
    for path, label in (("/erp/po/list?pageNum=1&pageSize=50", "采购订单"),
                        ("/erp/so/list?pageNum=1&pageSize=50", "销售订单")):
        resp = call("GET", path, token=token)
        rows = (resp.get("data") or {}).get("rows", []) if resp.get("code") == 200 else []
        if not rows:
            check(f"{label} 列表可读", False, str(resp.get("msg") or "无数据"))
            continue
        bad = []
        for row in rows:
            try:
                expect = round(float(row["totalAmount"]) * float(row["exchangeRate"]), 4)
                if abs(float(row["amountBase"]) - expect) > 0.01:
                    bad.append(row.get("orderNo"))
            except (KeyError, TypeError, ValueError):
                bad.append(row.get("orderNo", "?"))
        check(f"{label} 接口返回金额口径一致", len(bad) == 0, f"抽样 {len(rows)} 单，异常 {len(bad)} 单")


def main() -> int:
    print("=== M2-3 双币收口守门 ===")
    db_check()
    api_check()
    print("\n[说明] 汇率必填规则目前落在前端（po/so 页面）：后端与助理草稿链路仍可绕过，")
    print("       本脚本每次回归后跑一次即可发现新的 rate=1 脏单。后端设防列入下一轮。")
    print("\n结论：" + ("双币口径正常" if ok_all else "存在异常，见上方 FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
