"""LLM 接入：DeepSeek（OpenAI 兼容）。

没有配置 API Key 时进入 mock 模式：走一条固定工具链（search_docs），
用于验证「检索 → 产物块 → 审计」的骨架，不产生费用。
"""
from __future__ import annotations

import json

import httpx

from . import config


async def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    """统一返回 {content, tool_calls:[{id,name,arguments}], usage}。"""
    if not config.llm_enabled():
        return _mock_chat(messages)

    payload: dict = {
        "model": config.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": 0.2,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    async with httpx.AsyncClient(base_url=config.DEEPSEEK_BASE_URL, timeout=config.LLM_TIMEOUT) as client:
        resp = await client.post(
            "/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {config.DEEPSEEK_API_KEY}"},
        )
    resp.raise_for_status()
    body = resp.json()
    message = body["choices"][0]["message"]
    return {
        "content": message.get("content"),
        "tool_calls": [
            {
                "id": call["id"],
                "name": call["function"]["name"],
                "arguments": _loads(call["function"].get("arguments") or "{}"),
            }
            for call in (message.get("tool_calls") or [])
        ],
        "usage": body.get("usage", {}),
        "mock": False,
    }


def _loads(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


# ---------------------------------------------------------------- mock

def _mock_chat(messages: list[dict]) -> dict:
    last_user = next((m.get("content") or "" for m in reversed(messages) if m.get("role") == "user"), "")
    tool_msgs = [m for m in messages if m.get("role") == "tool"]

    if not tool_msgs:
        query = last_user.strip()[:40] or "采购制度"
        return {
            "content": None,
            "tool_calls": [{"id": "mock-call-1", "name": "search_docs", "arguments": {"query": query, "top_k": 3}}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
            "mock": True,
        }

    data = _loads(tool_msgs[-1].get("content") or "{}")
    hits = data.get("hits") or []
    confidence = data.get("confidence")
    if not hits:
        text = "（模拟模式）没有在知识库里找到相关条款。配置 DEEPSEEK_API_KEY 后会由模型组织答案。"
    elif confidence in ("weak", "none"):
        # 字面撞词不算依据：mock 也要守 SYSTEM_PROMPT 第 8 条，否则演示/审计里会出现假依据
        text = ("（模拟模式）知识库里没有与这个问题直接相关的条款，只能回答：公司制度与合同里没有相关规定。"
                "配置 DEEPSEEK_API_KEY 后会由模型组织答案。")
    else:
        top = hits[0]
        text = (f"（模拟模式）根据《{top['doc_title']}》{top['clause_no']}：{top['snippet']}\n"
                f"共召回 {len(hits)} 条条款，详见右侧引用。")
    return {"content": text, "tool_calls": [], "usage": {"prompt_tokens": 0, "completion_tokens": 0}, "mock": True}
