# -*- coding: utf-8 -*-
"""拍一张工作台真实对话的截图（含右侧产物块）。"""
from __future__ import annotations

import pathlib
import sys

from playwright.sync_api import sync_playwright

OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\docs\screenshots")
BASE = "http://127.0.0.1:8081"


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        page = ctx.pages[0]
        page.set_viewport_size({"width": 1600, "height": 900})
        page.goto(BASE + "/erp/workbench", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)

        # 如果被踢到登录页，先登录
        if "/login" in page.url:
            page.fill("input[type='text']", "admin")
            page.fill("input[type='password']", "admin123")
            page.locator("button:has-text('登 录')").click()
            page.wait_for_timeout(3000)
            page.goto(BASE + "/erp/workbench", wait_until="domcontentloaded")
            page.wait_for_timeout(3000)

        # 输入问题并发送
        box = page.locator("textarea").first
        box.click()
        box.fill("逾期交货合同怎么约定的？")
        page.locator("button:has-text('发送')").first.click()
        page.wait_for_timeout(9000)
        page.screenshot(path=str(OUT / "03b-工作台对话.png"))
        print("已截图 03b-工作台对话.png  回复出现:", page.locator(".bubble-text").count())
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
