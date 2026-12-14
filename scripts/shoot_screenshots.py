# -*- coding: utf-8 -*-
"""通过 CDP 连接本机 Chrome，登录 ERP 后逐页截图（开题报告用）。

前置：Chrome 以 --remote-debugging-port=9222 启动。
用法：python scripts/shoot_screenshots.py
"""
from __future__ import annotations

import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8081"
OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\docs\screenshots")
VIEWPORT = {"width": 1600, "height": 900}

PAGES = [
    ("02-首页看板", "/index"),
    ("03-智能工作台", "/erp/workbench"),
    ("04-采购订单", "/erp/po"),
    ("05-入库单", "/erp/receipt"),
    ("06-销售订单", "/erp/so"),
    ("07-出库单", "/erp/shipment"),
    ("08-库存余额", "/erp/stockBalance"),
    ("09-库存流水", "/erp/stockLog"),
    ("10-库存预警", "/erp/stockAlert"),
    ("11-供应商对账单", "/erp/statement"),
    ("12-库存调拨", "/erp/transfer"),
    ("13-物料主数据", "/erp/item"),
    ("14-供应商主数据", "/erp/supplier"),
    ("15-客户主数据", "/erp/customer"),
    ("16-仓库主数据", "/erp/warehouse"),
]


def login(page) -> bool:
    page.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2500)
    if "/login" not in page.url and page.query_selector("input[type='password']") is None:
        print("  已经登录，跳过")
        return True

    # 找输入框：按 placeholder/type 匹配
    inputs = page.query_selector_all("input")
    user_el = pass_el = None
    for el in inputs:
        tp = (el.get_attribute("type") or "").lower()
        ph = (el.get_attribute("placeholder") or "")
        if tp == "password" or "密" in ph:
            pass_el = el
        elif tp in ("text", "", "tel") and ("账" in ph or "户" in ph or "名" in ph or user_el is None):
            user_el = el
    print(f"  输入框: user={'有' if user_el else '无'} pass={'有' if pass_el else '无'}")

    if not user_el or not pass_el:
        for el in inputs[:6]:
            print("   input:", el.get_attribute("type"), repr(el.get_attribute("placeholder")))
        return False

    user_el.fill("admin")
    pass_el.fill("admin123")

    btn = None
    for b in page.query_selector_all("button"):
        txt = (b.inner_text() or "").replace(" ", "")
        if "登" in txt and "录" in txt:
            btn = b
            break
    if btn is None:
        print("  未找到登录按钮")
        return False
    btn.click()
    try:
        page.wait_for_function("() => !location.pathname.startsWith('/login')", timeout=25000)
    except Exception:  # noqa: BLE001
        print("  登录后仍在登录页，URL:", page.url)
        return False
    page.wait_for_timeout(2500)
    print("  登录成功 ->", page.url)
    return True


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.pages[0] if context.pages else context.new_page()
        page.set_viewport_size(VIEWPORT)

        if not login(page):
            return 1
        page.screenshot(path=str(OUT / "01-登录页.png"))  # 登录后首页，登录页另拍
        # 重拍登录页（退出登录状态前先拍不现实，这里补一张登录页需要清 token）
        print("  首页已截图")

        for name, path in PAGES:
            page.goto(BASE + path, wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT / f"{name}.png"))
            print(f"  [{name}] ok")

        # 采购订单打印预览
        try:
            page.goto(BASE + "/erp/po", wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(2000)
            page.locator("button:has-text('打印')").first.click(timeout=10000)
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT / "17-采购订单打印预览.png"))
            print("  [17-采购订单打印预览] ok")
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
        except Exception as exc:  # noqa: BLE001
            print("  打印预览失败:", exc)

        browser.close()
    print("完成，输出目录:", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
