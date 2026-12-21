# -*- coding: utf-8 -*-
"""工具层契约测试：参数解析 + 指标口径（**不需要 LLM / API Key**）。

来历：2026-11-11 M3-03 真机联调发现 3 个 bug，51 项既有测试一个都没抓到，
因为没人从「用户给的编号怎么解析」和「空值怎么算」这两个角度测过：
  1. `get_supplier_profile` 只认名称 → 用户说「供应商3000001」（主键 ID）查不到；
  2. `query_stock` 把主键 ID 当编码查（`itemCode=1000001` 返回 0 行）→ 库存问题全答不出来；
  3. `get_kpi(overdue_orders)` 两个错误：过滤 `status=2`（部分入库，语义相反），
     且 `"" < today` 恒真，把没填期望到货日的单全算成逾期（一度 74 单，真值 4 单）；
     `purchase_amount` 收 `period` 却从不过滤，答「上个月」时给的是全部金额。

本脚本把这几条钉死：任何回退都会 FAIL。全部断言都与 MySQL 真值交叉验证，不做自证。
退出码：0 = 全过；1 = 有 FAIL。
"""
from __future__ import annotations

import asyncio
import json
import sys
import urllib.request

from app import db, tools
from app.tools import ToolContext, ToolError

CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
SUPPLIER_ID = 3000001
ITEM_ID = 1000001

FAILS: list[str] = []
TOTAL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global TOTAL
    TOTAL += 1
    print(f"[{'OK ' if ok else 'FAIL'}] {name}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def login() -> str:
    req = urllib.request.Request(
        "http://127.0.0.1:8080/auth/login",
        data=json.dumps({"clientId": CLIENT_ID, "grantType": "password",
                         "username": "admin", "password": "admin123"}).encode(),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("clientid", CLIENT_ID)
    return json.loads(urllib.request.urlopen(req, timeout=30).read())["data"]["access_token"]


async def expect_tool_error(coro) -> str:
    try:
        await coro
        return ""
    except ToolError as exc:
        return str(exc)
    except Exception as exc:  # noqa: BLE001
        return f"__WRONG_TYPE__ {type(exc).__name__}: {exc}"


async def main() -> int:
    ctx = ToolContext(token=login())

    # ---------- A. 供应商：4 种写法必须落到同一条档案 ----------
    truth = db.query("select id, supplier_name, currency, payment_days from md_supplier where id=%s",
                     (SUPPLIER_ID,))
    if not truth:
        print("[FAIL] 前置数据缺失：md_supplier 里没有 3000001")
        return 1
    t = truth[0]
    cases = {
        "supplier_id=3000001": tools.get_supplier_profile(supplier_id=SUPPLIER_ID, ctx=ctx),
        "keyword='3000001'（纯数字当 ID）": tools.get_supplier_profile(keyword=str(SUPPLIER_ID), ctx=ctx),
        "keyword='SUP001'（编码）": tools.get_supplier_profile(keyword="SUP001", ctx=ctx),
        "keyword='供应商001'（名称）": tools.get_supplier_profile(keyword=t["supplier_name"], ctx=ctx),
    }
    for label, coro in cases.items():
        try:
            r = await coro
            s = r.get("supplier") or {}
            ok = (int(s.get("id") or 0) == SUPPLIER_ID
                  and s.get("currency") == t["currency"]
                  and int(s.get("paymentDays") or 0) == int(t["payment_days"]))
            check(f"供应商解析 {label}", ok,
                  f"-> id={s.get('id')} {s.get('currency')} 账期{s.get('paymentDays')}天")
        except Exception as exc:  # noqa: BLE001
            check(f"供应商解析 {label}", False, f"{type(exc).__name__}: {exc}")

    # ---------- B. 物料：3 种写法必须落到同一物料，库存合计与库一致 ----------
    item_truth = db.query("select item_code, item_name from md_item where id=%s", (ITEM_ID,))
    stock_truth = db.query("select coalesce(sum(qty),0) q from inv_stock where item_id=%s", (ITEM_ID,))
    want_qty = float(stock_truth[0]["q"]) if stock_truth else 0.0
    item_cases = {
        "item_code='1000001'（纯数字当 ID）": tools.query_stock(item_code=str(ITEM_ID), ctx=ctx),
        f"item_code='{item_truth[0]['item_code']}'（编码）": tools.query_stock(
            item_code=item_truth[0]["item_code"], ctx=ctx),
        "item_id=1000001": tools.query_stock(item_id=ITEM_ID, ctx=ctx),
    }
    for label, coro in item_cases.items():
        try:
            r = await coro
            got = sum(float(x.get("qty") or 0) for x in r.get("rows") or [])
            check(f"库存解析 {label}", int(r.get("item_id") or 0) == ITEM_ID and abs(got - want_qty) < 1e-6,
                  f"-> item_id={r.get('item_id')} 合计{got:g}（库内 {want_qty:g}）")
        except Exception as exc:  # noqa: BLE001
            check(f"库存解析 {label}", False, f"{type(exc).__name__}: {exc}")

    # ---------- B2. 库存口径：账面 / 锁定 / 可用（M3-03 第三批）----------
    # 为什么单列：用户问「还有多少库存」时，账面 2763、锁定 70、可用 2693 是三个数。
    # 原实现只把多仓原始行丢给模型，模型要么自己加、要么只报某一行，加错没人发现。
    ql = db.query("select coalesce(sum(qty),0) q, coalesce(sum(locked_qty),0) l, count(*) c "
                  "from inv_stock where item_id=%s", (ITEM_ID,))[0]
    want_q, want_l, want_rows = float(ql["q"]), float(ql["l"]), int(ql["c"])
    s = await tools.query_stock(item_id=ITEM_ID, ctx=ctx)
    check("库存口径 账面/锁定/可用 与库一致",
          abs(s["qtyTotal"] - want_q) < 1e-6
          and abs(s["lockedTotal"] - want_l) < 1e-6
          and abs(s["availableTotal"] - (want_q - want_l)) < 1e-6,
          f"-> 账面{s['qtyTotal']:g} 锁定{s['lockedTotal']:g} 可用{s['availableTotal']:g}"
          f"（库内 {want_q:g}/{want_l:g}）")
    check("库存 分仓汇总与库内行数、合计一致",
          len(s["byWarehouse"]) == want_rows
          and abs(sum(w["qty"] for w in s["byWarehouse"]) - want_q) < 1e-6,
          f"-> {len(s['byWarehouse'])} 仓 / 库内 {want_rows} 行")
    check("库存 未截断时 truncated=False",
          s["truncated"] is False and s["returned"] == s["total"],
          f"-> returned={s['returned']} total={s['total']} truncated={s['truncated']}")
    check("库存 note 写明可用口径、禁止自己再加", "availableTotal" in s["note"] and "不要自己再加" in s["note"],
          f"-> {s['note'][:40]}…")

    zero = db.query("select s.item_id from inv_stock s where s.qty=0 order by s.item_id limit 1")
    if zero:
        z_item = int(zero[0]["item_id"])
        zr = await tools.query_stock(item_id=z_item, ctx=ctx)
        check("零库存物料 返回 0 而不是报错/空手",
              zr["qtyTotal"] == 0 and zr["availableTotal"] == 0 and zr["returned"] >= 1,
              f"-> item={z_item} 账面{zr['qtyTotal']:g} 行数{zr['returned']}")
    else:
        check("零库存物料 用例", True, "-> 库里暂无 qty=0 的记录，跳过（不算失败）")

    # ---------- C. 负例：查不到要给可读错误，不能抛别的异常 ----------
    for label, coro, kw in (
        ("不存在物料", tools.query_stock(item_code="9999999", ctx=ctx), "未找到物料"),
        ("不存在供应商", tools.get_supplier_profile(keyword="不存在XYZ", ctx=ctx), "未找到供应商"),
        ("不支持的指标", tools.get_kpi("no_such_metric", ctx=ctx), "暂不支持"),
    ):
        msg = await expect_tool_error(coro)
        check(f"负例 {label} 返回可读错误", bool(msg) and "__WRONG_TYPE__" not in msg and kw in msg,
              f"-> {msg[:60]}")

    # ---------- D. overdue_orders：与 MySQL 逐单对齐 ----------
    overdue = await tools.get_kpi("overdue_orders", ctx=ctx)
    db_overdue = db.query(
        "select order_no from po_order where status='1' and expect_date is not null and expect_date < curdate()")
    want_nos = {r["order_no"] for r in db_overdue}
    got_nos = set(overdue.get("orderNos") or [])
    check("overdue_orders 数量与库一致", int(overdue["value"]) == len(want_nos),
          f"-> 工具 {overdue['value']} 单 / 库内 {len(want_nos)} 单")
    check("overdue_orders 单号与库一致", got_nos == want_nos,
          f"-> 工具 {sorted(got_nos)} / 库内 {sorted(want_nos)}")

    # 空 expectDate 不得算逾期（这是当时 74 单误报的直接原因）
    null_cnt = db.query(
        "select count(*) c from po_order where status='1' and expect_date is null")
    null_n = int(null_cnt[0]["c"]) if null_cnt else 0
    check("空 expectDate 不被算成逾期", int(overdue["value"]) < int(overdue["sample"] or 0) or null_n == 0,
          f"-> 已审核 {overdue['sample']} 单，其中空到货日 {null_n} 单，判定逾期 {overdue['value']} 单")

    # ---------- E. purchase_amount：按期间过滤，与库逐月对齐 ----------
    for month in ("2026-10", "2026-11"):
        r = await tools.get_kpi("purchase_amount", month, ctx=ctx)
        truth_sum = db.query(
            "select coalesce(sum(amount_base),0) s from po_order "
            "where status='1' and del_flag='0' and order_date >= %s and order_date < date_add(%s, interval 1 month)",
            (month + "-01", month + "-01"))
        want = float(truth_sum[0]["s"]) if truth_sum else 0.0
        check(f"purchase_amount {month} 与库一致", abs(float(r["value"]) - want) < 0.01,
              f"-> 工具 {r['value']} / 库内 {want:.2f}")

    all_amt = await tools.get_kpi("purchase_amount", "", ctx=ctx)
    truth_all = db.query("select coalesce(sum(amount_base),0) s from po_order where status='1' and del_flag='0'")
    want_all = float(truth_all[0]["s"]) if truth_all else 0.0
    check("purchase_amount 未指定期间=全部已审核", abs(float(all_amt["value"]) - want_all) < 0.01,
          f"-> 工具 {all_amt['value']} / 库内 {want_all:.2f}")

    # ---------- F. 列表样本完整性：不能让「前 20 条里没有」变成「不存在」 ----------
    # 2026-11-11 第二轮：默认 page_size=20，而库里有 88 张已审核单，
    # 4 张真实逾期单**一张都不在前 20 条里** → 模型自己筛列表必然答「没有逾期单」。
    total_approved = db.query("select count(*) c from po_order where status='1'")
    want_total = int(total_approved[0]["c"]) if total_approved else 0
    page = await tools.query_purchase_orders(status="1", ctx=ctx)
    check("列表默认回传被标记为 truncated",
          int(page["total"]) == want_total and int(page["returned"]) == min(20, want_total)
          and bool(page["truncated"]) == (want_total > 20),
          f"-> total={page['total']}（库内 {want_total}）returned={page['returned']} truncated={page['truncated']}")
    check("列表 truncated 时给出「样本不全」提示",
          (not page["truncated"]) or "不要用" in (page.get("note") or ""),
          f"-> note={page.get('note') or '（无）'}")

    # overdue_only：必须与 MySQL 逐单对齐，且扫描的是全量而不是前 20 条
    over_list = await tools.query_purchase_orders(overdue_only=True, ctx=ctx)
    got_over = {r.get("orderNo") for r in over_list["rows"]}
    check("overdue_only 单号与库一致", got_over == want_nos,
          f"-> 工具 {sorted(got_over)} / 库内 {sorted(want_nos)}")
    check("overdue_only 扫描全量已审核单（不受 page_size 限制）",
          int(over_list["scanned"]) == want_total,
          f"-> scanned={over_list['scanned']} / 库内 {want_total}")
    check("overdue_only 与 get_kpi 口径一致",
          int(over_list["total"]) == int(overdue["value"]),
          f"-> 列表 {over_list['total']} 单 / 指标 {overdue['value']} 单")

    # 逾期单里不能出现空 expectDate（否则就是 74 单误报的复发）
    bad_null = [r.get("orderNo") for r in over_list["rows"] if not r.get("expectDate")]
    check("overdue_only 结果不含空到货日", not bad_null, f"-> 异常行 {bad_null}")

    # ---------- G. 状态码要给人话，不给裸数字 ----------
    label_truth = {"0": "草稿", "1": "已审核", "2": "部分入库", "3": "全部入库", "4": "已关闭"}
    check("status_label 全码表映射", all(tools.status_label(k) == v for k, v in label_truth.items()),
          f"-> {[tools.status_label(k) for k in label_truth]}")
    check("status_label 未知值原样返回", tools.status_label("9") == "9" and tools.status_label(None) == "",
          f"-> 9='{tools.status_label('9')}' None='{tools.status_label(None)}'")
    labels_ok = all(r.get("statusLabel") == label_truth.get(str(r.get("status"))) for r in page["rows"])
    check("列表每行都带中文 statusLabel", labels_ok and bool(page["rows"]),
          f"-> 样例 {page['rows'][0].get('statusLabel') if page['rows'] else '-'}")
    check("列表保留原始 status 字段（不破坏下游）",
          all("status" in r for r in page["rows"]))

    # ---------- H. 草稿的输入校验：缺价必须拒绝，不能静默建 0 元单 ----------
    for label, kwargs, kw in (
        ("缺单价", {"items": [{"item_id": ITEM_ID, "qty": 2}]}, "缺少单价"),
        ("单价为 0", {"items": [{"item_id": ITEM_ID, "qty": 2, "price": 0}]}, "必须大于 0"),
        ("数量为 0", {"items": [{"item_id": ITEM_ID, "qty": 0, "price": 1}]}, "数量必须大于 0"),
        ("缺物料", {"items": [{"qty": 2, "price": 1}]}, "缺少物料"),
    ):
        msg = await expect_tool_error(
            tools.create_po_draft(supplier_id=SUPPLIER_ID, ctx=ctx, **kwargs))
        check(f"草稿校验 {label} 被拒绝", bool(msg) and "__WRONG_TYPE__" not in msg and kw in msg,
              f"-> {msg[:60]}")

    # 用物料编码（而非主键）也要能建草稿，且金额正确
    code = item_truth[0]["item_code"]
    draft = await tools.create_po_draft(
        supplier_id=SUPPLIER_ID, items=[{"item_id": code, "qty": 4, "price": 2.5}], ctx=ctx)
    check("草稿接受物料编码并解析到主键",
          int(draft["items"][0]["itemId"]) == ITEM_ID and abs(float(draft["totalAmount"]) - 10.0) < 1e-6,
          f"-> itemId={draft['items'][0]['itemId']} 金额={draft['totalAmount']}")
    tools.drop_draft(draft["token"])

    # ---------- G. 订单明细：精确命中 vs 模糊命中必须能区分 ----------
    # 接口的 orderNo 是模糊匹配。传「PO2026」会命中任意一张，原实现直接当精确命中返回明细，
    # 用户会拿到**另一张单**的明细且毫无提示。这里把两种情形都钉住。
    any_no = db.query("select order_no from po_order where status='1' order by id limit 1")
    if any_no:
        real_no = str(any_no[0]["order_no"])
        d = await tools.query_order_detail(order_no=real_no, ctx=ctx)
        check("明细 完整单号 matchedBy=exact",
              d["matchedBy"] == "exact" and d["order"]["orderNo"] == real_no,
              f"-> {d['matchedBy']} / {d['order']['orderNo']}")
        want_lines = db.query("select count(*) c from po_order_item where order_id=%s",
                              (d["order"]["id"],))[0]["c"]
        check("明细 行数与库一致", len(d["items"]) == int(want_lines),
              f"-> 工具 {len(d['items'])} 行 / 库内 {want_lines} 行")

    prefix = str(any_no[0]["order_no"])[:6] if any_no else "PO2026"
    fuzzy = await tools.query_order_detail(order_no=prefix, ctx=ctx)
    check("明细 模糊单号 matchedBy=fuzzy 且给候选",
          fuzzy["matchedBy"] == "fuzzy" and bool(fuzzy.get("candidates")),
          f"-> {fuzzy['matchedBy']} 候选 {len(fuzzy.get('candidates') or [])} 个")
    check("明细 模糊命中必须提示「不一定是用户指的那张」",
          "不一定" in (fuzzy.get("note") or ""),
          f"-> {(fuzzy.get('note') or '')[:40]}…")

    msg = await expect_tool_error(tools.query_order_detail(order_no="PO99999999999999", ctx=ctx))
    check("明细 不存在的单号返回可读错误", bool(msg) and "未找到订单" in msg, f"-> {msg[:50]}")

    print()
    print(f"=== 汇总：{TOTAL - len(FAILS)}/{TOTAL} 项 OK ===")
    if FAILS:
        print("FAIL 项：" + "、".join(FAILS))
        return 1
    print("结论：工具参数解析与指标口径均与数据库一致")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
