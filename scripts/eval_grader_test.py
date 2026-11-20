# -*- coding: utf-8 -*-
"""判分器自测：**不需要 LLM、不需要 API Key、不需要数据库**。

来历：2026-11-11 M3-03 第一版 7 题里，有 2 题失败不是模型错，而是**断言写错**
（E7 的 expect_tools 与 note 自相矛盾；E5/E6 要求全部命中，惩罚了合理交互）。
第二版又把 E4 判成 ✅ 而数字其实是错的（只验工具选择、不验数字）。

所以评测体系本身需要被测试：
  1. 数字断言必须**独立成数**——真值 4 单时，「账期 45 天」里的 4 不算命中；
  2. 数字写法差异要容忍——`18590` / `18,590.00` / `1.86万` 都算对；
  3. 工具选择：expect_tools 严格、expect_tools_any 宽松、forbid_tools 禁止；
  4. 取不到真值时**必须判失败**，不能「跳过数字断言」假装通过。

任一断言回退（比如有人把 num_hit 改回 `in reply`）本脚本立刻 FAIL。
退出码：0 = 全过；1 = 有 FAIL。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD_PATH = ROOT / "scripts" / "eval_e2e.py"

spec = importlib.util.spec_from_file_location("eval_e2e", MOD_PATH)
ev = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
sys.modules["eval_e2e"] = ev
spec.loader.exec_module(ev)  # type: ignore[union-attr]

OK = 0
BAD = 0


def got(reply: str, tools: list[str] | None = None, mock: bool = False,
        status: str = "ok", error: str | None = None) -> dict:
    return {
        "error": error,
        "reply": reply,
        "trace": {
            "mock": mock,
            "tools": [{"name": t, "args": {}, "status": status} for t in (tools or [])],
        },
    }


def check(name: str, cond: bool, detail: str = "") -> None:
    global OK, BAD
    if cond:
        OK += 1
        print(f"[OK ] {name}" + (f"  -> {detail}" if detail else ""))
    else:
        BAD += 1
        print(f"[FAIL] {name}" + (f"  -> {detail}" if detail else ""))


def fails_of(item: dict, g: dict, truth: dict | None) -> list[str]:
    return ev.judge(item, g, allow_mock=False, truth=truth)


OVERDUE = {
    "metric": "overdue_orders",
    "count": 4,
    "orderNos": ["PO20261018000002", "PO2026111013591297"],
}
OVERDUE_ITEM = {"expect_tools_any": ["get_kpi", "query_purchase_orders"],
                "expect_kpi": {"metric": "overdue_orders"}, "answer_points": ["逾期"]}
AMOUNT_ITEM = {"expect_tools": ["get_kpi"],
               "expect_kpi": {"metric": "purchase_amount", "period": "prev_month"}}


def main() -> int:
    print("=== 一、数字必须独立成数（防子串误命中）===")
    f = fails_of(OVERDUE_ITEM, got("目前没有逾期未入库的采购单。", ["get_kpi"]), OVERDUE)
    check("回答「无逾期」被判失败", any("真值单数 4" in x for x in f), str(f[:1]))

    f = fails_of(OVERDUE_ITEM, got("这些单的账期分别是 45 天和 47 天，都在正常范围内。", ["get_kpi"]), OVERDUE)
    check("「45/47」不会被当成「4 单」", any("真值单数 4" in x for x in f), str(f[:1]))

    f = fails_of(OVERDUE_ITEM, got("共 4 张：PO20261018000002、PO2026111013591297。", ["get_kpi"]), OVERDUE)
    check("「共 4 张」+ 真实单号 通过", not f, str(f))

    f = fails_of(OVERDUE_ITEM, got("共 4 张，单号是 PO99999999999999。", ["get_kpi"]), OVERDUE)
    check("单数对但单号是编的 → 失败", any("真实逾期单号" in x for x in f), str(f))

    print("\n=== 二、金额写法差异要容忍 ===")
    truth_amount = {"metric": "purchase_amount", "period": "2026-10", "value": 18590.0,
                    "orders": 95}
    for text, want in [
        ("上月采购总额 18,590.00 元。", True),
        ("上月采购总额 18590 元。", True),
        ("上月采购总额 1.86 万元。", True),
        ("上月采购总额 17,860.00 元。", False),   # 第一版的错误答案
        ("上月采购总额 185900 元。", False),      # 边界：不能把 18590 命中成 185900
        ("上月没有采购。", False),
    ]:
        f = fails_of(AMOUNT_ITEM, got(text, ["get_kpi"]), truth_amount)
        passed = not any("数字与库内真值不符" in x for x in f)
        check(f"金额「{text}」", passed == want, f"期望{'通过' if want else '失败'}，实得{'通过' if passed else '失败'}")

    print("\n=== 三、数量 / 账期 / 库存同类断言 ===")
    f = fails_of({"expect_kpi": {"metric": "order_count", "status": "0"}},
                 got("草稿状态的采购单共 95 张。", ["query_purchase_orders"]),
                 {"metric": "order_count", "status": "0", "count": 95})
    check("草稿 95 张 通过", not f, str(f))

    f = fails_of({"expect_kpi": {"metric": "order_count", "status": "0"}},
                 got("草稿状态的采购单共 950 张。", ["query_purchase_orders"]),
                 {"metric": "order_count", "status": "0", "count": 95})
    check("950 不能命中 95", any("数量与库内真值不符" in x for x in f), str(f))

    f = fails_of({"expect_kpi": {"metric": "supplier_payment_days"}},
                 got("该供应商账期是 45 天。", ["get_supplier_profile"]),
                 {"metric": "supplier_payment_days", "value": 45.0})
    check("账期 45 天 通过", not f, str(f))

    f = fails_of({"expect_kpi": {"metric": "stock_qty"}},
                 got("当前库存合计 2763。", ["query_stock"]),
                 {"metric": "stock_qty", "value": 2763.0})
    check("库存 2763 通过", not f, str(f))

    # 库存有两个正确口径：账面 2763 / 可用 2693（账面 − 锁定 70）
    stock_truth = {"metric": "stock_qty", "value": 2763.0, "available": 2693.0}
    f = fails_of({"expect_kpi": {"metric": "stock_qty"}},
                 got("账面 2763，其中锁定 70，可用 2693。", ["query_stock"]), stock_truth)
    check("库存 同时报账面与可用 → 通过", not f, str(f))

    f = fails_of({"expect_kpi": {"metric": "stock_qty"}},
                 got("可用 2693。", ["query_stock"]), stock_truth)
    check("库存 只报可用 2693 → 也算对", not f, str(f))

    f = fails_of({"expect_kpi": {"metric": "stock_qty"}},
                 got("2 号仓有 2100。", ["query_stock"]), stock_truth)
    check("库存 把分仓某一行当合计 → 失败", any("数字与库内真值不符" in x for x in f), str(f))

    print("\n=== 四、真值缺失必须判失败（不能假装通过）===")
    f = fails_of(OVERDUE_ITEM, got("共 4 张：PO20261018000002。", ["get_kpi"]), None)
    check("truth=None → 失败而不是跳过", any("不能当作通过" in x for x in f), str(f))

    print("\n=== 五、工具选择断言 ===")
    f = fails_of({"expect_tools": ["get_kpi"]}, got("上个月采购总额 18,590.00 元。", []), 
                 truth_amount)
    check("expect_tools 未调用 → 失败", any("工具选择缺失" in x for x in f), str(f))

    f = fails_of({"expect_tools_any": ["query_purchase_orders", "query_order_detail"]},
                 got("最近三张采购单分别是……", ["query_order_detail"]), None)
    check("expect_tools_any 命中其一 → 通过", not f, str(f))

    f = fails_of({"expect_tools_any": ["get_supplier_profile"], "forbid_tools": ["create_po_draft"]},
                 got("已为你建好草稿，请确认。", ["get_supplier_profile", "create_po_draft"]), None)
    check("forbid_tools 被违反 → 失败", any("不该调用" in x for x in f), str(f))

    print("\n=== 六、假绿防线（mock / 报错 / 空回答）===")
    f = fails_of({}, got("这是模拟模式的回答，内容够长了吧。", ["get_kpi"]), None)
    check("出现「模拟模式」→ 失败", any("模拟模式" in x for x in f), str(f))

    f = fails_of({}, got("随便写点什么凑长度。", ["get_kpi"], mock=True), None)
    check("trace.mock=true → 失败", any("mock 模式" in x for x in f), str(f))

    f = fails_of({}, got("", ["get_kpi"], error="HTTP 500"), None)
    check("调用报错 → 失败", any("调用失败" in x for x in f), str(f))

    f = fails_of({}, got("短", ["get_kpi"]), None)
    check("回答过短 → 失败", any("回答过短" in x for x in f), str(f))

    f = fails_of({}, got("查到了，但工具挂了。", ["get_kpi"], status="error"), None)
    check("工具 status=error → 失败", any("工具执行报错" in x for x in f), str(f))

    print(f"\n=== 汇总：{OK}/{OK + BAD} 项 OK ===")
    if BAD:
        print("结论：判分器有回退，数字断言可能假绿，必须先修判分器")
        return 1
    print("结论：判分器行为符合预期（独立成数 / 容忍写法 / 缺真值即失败 / 不放过假绿）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
