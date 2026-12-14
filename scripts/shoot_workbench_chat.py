# -*- coding: utf-8 -*-
"""重拍工作台对话截图（真实 LLM，配置 DEEPSEEK_API_KEY 后使用）。"""
from __future__ import annotations

import pathlib
import sys

from playwright.sync_api import sync_playwright

OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\docs\screenshots")
BASE = "http://127.0.0.1:8081"


def wait_reply(page, timeout_ms: int = 90000) -> str:
    """等待最后一条 assistant 气泡出现内容且发送按钮不再 loading。"""
    page.wait_for_function(
        """() => {
            const bubbles = document.querySelectorAll('.msg.assistant .bubble-text');
            if (!bubbles.length) return false;
            const last = bubbles[bubbles.length - 1].innerText || '';
            const btn = [...document.querySelectorAll('button')].find(b => (b.innerText||'').includes('发送'));
            const loading = btn && (btn.className || '').includes('is-loading');
            return last.trim().length > 20 && !loading;
        }""",
        timeout=timeout_ms,
    )
    page.wait_for_timeout(1200)
    return page.locator(".msg.assistant .bubble-text").last.inner_text()


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        page = ctx.pages[0]
        page.set_viewport_size({"width": 1600, "height": 900})
        page.goto(BASE + "/erp/workbench", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)

        if "/login" in page.url:
            page.fill("input[type='text']", "admin")
            page.fill("input[type='password']", "admin123")
            page.locator("button:has-text('登 录')").click()
            page.wait_for_timeout(3000)
            page.goto(BASE + "/erp/workbench", wait_until="domcontentloaded")
            page.wait_for_timeout(3000)

        box = page.locator("textarea").first

        # 问题 1：RAG 引用
        box.click()
        box.fill("逾期交货合同怎么约定的？")
        page.locator("button:has-text('发送')").first.click()
        reply1 = wait_reply(page)
        page.screenshot(path=str(OUT / "03b-工作台对话.png"))
        print("03b 完成，回复长度:", len(reply1))

        # 问题 2：业务数据查询（展示表格产物）
        box.click()
        box.fill("有哪些已审核但还没到货的订单？")
        page.locator("button:has-text('发送')").first.click()
        reply2 = wait_reply(page)
        page.screenshot(path=str(OUT / "03c-工作台数据查询.png"))
        print("03c 完成，回复长度:", len(reply2))

        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
