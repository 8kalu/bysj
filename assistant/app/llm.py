"""仅在需要解析只读查询参数时调用 DeepSeek。"""
from __future__ import annotations

import json

import httpx

from . import config


async def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    """统一返回 {content, tool_calls:[{id,name,arguments}], usage}。"""
    if not config.llm_enabled():
        raise RuntimeError("未配置模型服务")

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
    }


def _loads(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}
