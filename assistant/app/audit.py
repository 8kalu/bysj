"""审计落库：每次对话一条 ai_audit_log。"""
from __future__ import annotations

import json
import random
import time

from . import db


def _new_id() -> int:
    return int(time.time() * 1000) * 100000 + random.randint(0, 99999)


def write(*, session_id: str, user_id: int | None, dept_id: int | None, question: str,
          intent: str, tool_trace: list[dict], blocks: list[dict], answer: str,
          latency_ms: int, token_in: int, token_out: int,
          is_denied: bool = False, deny_reason: str | None = None) -> int:
    tool_names = ",".join(t["name"] for t in tool_trace) or None
    tool_params = json.dumps([{"name": t["name"], "args": t.get("args")} for t in tool_trace],
                             ensure_ascii=False)[:4000] if tool_trace else None
    tool_result = json.dumps({"blocks": [b.get("type") for b in blocks],
                              "tools": [{"name": t["name"], "status": t["status"]} for t in tool_trace]},
                             ensure_ascii=False)[:2000] if blocks or tool_trace else None
    hit_docs = ",".join(
        str(item.get("chunkId"))
        for b in blocks if b.get("type") == "citation_list"
        for item in (b.get("items") or [])
    )[:500] or None

    audit_id = _new_id()
    db.execute(
        """
        insert into ai_audit_log
            (id, session_id, user_id, dept_id, question, intent, tool_name, tool_params,
             tool_result, answer, hit_docs, latency_ms, token_in, token_out,
             is_denied, deny_reason, create_time)
        values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
        """,
        (audit_id, session_id, user_id, dept_id, question, intent, tool_names, tool_params,
         tool_result, answer[:4000] if answer else None, hit_docs, latency_ms, token_in, token_out,
         "1" if is_denied else "0", deny_reason),
    )
    return audit_id
