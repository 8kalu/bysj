# -*- coding: utf-8 -*-
"""验证 /chat/stream 的 SSE 事件序列，以及检索闸门在产物块上的表现。

两个场景：
1. 正常问题（confidence=strong）→ meta/step_start/step_end/block/done，引用块无低置信提示
2. 知识库外问题（confidence=weak）→ 首块为「低置信度检索」提示，citation_list.confidence=weak

退出码：0 = 两个场景都符合预期；1 = 有断言失败（原先只打印不返码，属假绿）。
"""
from __future__ import annotations

import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8000"
ERP = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"


def post(url: str, payload: dict, headers: dict | None = None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    return urllib.request.urlopen(req, timeout=60)


def stream(question: str, session: str, token: str) -> tuple[list[dict], list[dict]]:
    """跑一次流式对话，返回 (事件列表, 最终 blocks)。"""
    resp = post(f"{BASE}/chat/stream", {
        "sessionId": session,
        "question": question,
        "token": token,
    })
    print("HTTP", resp.status, "| content-type:", resp.headers.get("content-type"))

    events: list[dict] = []
    blocks: list[dict] = []
    for raw in resp:
        line = raw.decode("utf-8", "ignore").strip()
        if not line.startswith("data:"):
            continue
        ev = json.loads(line[5:].strip())
        events.append(ev)
        kind = ev.get("type")
        if kind == "step_start":
            print(f"  → step_start  {ev['tool']}  args={ev.get('args')}")
        elif kind == "step_end":
            print(f"  ← step_end    {ev['tool']}  {ev['status']}  {ev['ms']}ms")
        elif kind == "block":
            print(f"  ■ block       {ev['block'].get('type')}  {ev['block'].get('title', '')}")
        elif kind == "done":
            blocks = ev.get("blocks") or []
            print(f"  ✓ done        reply={ev['reply'][:40]}… blocks={len(blocks)} auditId={ev['auditId']}")
        elif kind == "error":
            print(f"  ✗ error       {ev.get('message')}")
    return events, blocks


def main() -> int:
    login = json.loads(post(f"{ERP}/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }, {"clientid": CLIENT_ID}).read().decode())
    token = login["data"]["access_token"]
    failures: list[str] = []

    # ---------- 场景 1：正常问题，应 strong ----------
    print("=== 场景 1：知识库内问题（期望 strong）===")
    events, blocks = stream("逾期交货合同怎么约定的？", "sse-1", token)
    kinds = [e["type"] for e in events]
    print("\n事件序列:", kinds)
    if not ("step_start" in kinds and "step_end" in kinds and "block" in kinds and kinds[-1] == "done"):
        failures.append("场景1 事件序列不完整（缺 step_start/step_end/block/done）")

    cites = [b for b in blocks if b.get("type") == "citation_list"]
    if not cites:
        failures.append("场景1 没有 citation_list 块")
    else:
        conf = cites[0].get("confidence")
        print(f"引用块 confidence={conf}，条目字段含 matchedTerms="
              f"{'matchedTerms' in (cites[0]['items'][0] if cites[0].get('items') else {})}")
        if conf != "strong":
            failures.append(f"场景1 引用块 confidence 应为 strong，实际 {conf}")
        if cites[0].get("items") and "matchedTerms" not in cites[0]["items"][0]:
            failures.append("场景1 引用项缺少 matchedTerms 字段")
        if any(b.get("title") == "低置信度检索" for b in blocks):
            failures.append("场景1 不该出现低置信度提示块")

    # ---------- 场景 2：库外问题，应 weak ----------
    print("\n=== 场景 2：知识库外问题（期望 weak）===")
    events2, blocks2 = stream("商标注册的流程和费用是多少？", "sse-2", token)
    kinds2 = [e["type"] for e in events2]
    print("\n事件序列:", kinds2)
    if kinds2[-1] != "done":
        failures.append("场景2 未正常结束（最后事件不是 done）")

    warn = [b for b in blocks2 if b.get("title") == "低置信度检索"]
    cites2 = [b for b in blocks2 if b.get("type") == "citation_list"]
    print(f"低置信提示块 {len(warn)} 个；引用块 confidence="
          f"{cites2[0].get('confidence') if cites2 else '无引用块'}")
    if not warn:
        failures.append("场景2 缺少「低置信度检索」提示块")
    elif blocks2.index(warn[0]) != 0:
        failures.append("场景2 低置信度提示块应排在第一位")
    if not cites2:
        failures.append("场景2 没有 citation_list 块（字面撞词仍应呈现给用户并标注）")
    elif cites2[0].get("confidence") != "weak":
        failures.append(f"场景2 引用块 confidence 应为 weak，实际 {cites2[0].get('confidence')}")

    print()
    if failures:
        for f in failures:
            print(f"[FAIL] {f}")
        print("结论：SSE / 闸门链路存在不符预期项")
        return 1
    print("结论：SSE 链路与检索闸门均正常")
    return 0


if __name__ == "__main__":
    sys.exit(main())
