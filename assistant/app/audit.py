"""已完成的对话审计和采购确认流水。"""
from __future__ import annotations

import json
import re
import secrets
import time

import pymysql

from . import db, draft_store

_HISTORY_TURNS = 6
_TEXT_LIMIT = 4000
_AUTH_TEXT = re.compile(
    r"(?i)(?:bearer\s+\S+|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|"
    r"sk-[A-Za-z0-9_-]{12,}|(?:password|api[_-]?key|token|密码)\s*[:=：]\s*[^\s，。；,;]+)"
)
_RETRYABLE = {1205, 1213, 2003, 2006, 2013}


def _text(value: str) -> str:
    return _AUTH_TEXT.sub("[已隐藏凭据]", value or "")[:_TEXT_LIMIT]


def write(*, event_key: str, session_id: str, user_id: int, dept_id: int | None,
          question: str, intent: str, tool_trace: list[dict], blocks: list[dict], answer: str,
          latency_ms: int, token_in: int, token_out: int, memory: dict | None = None) -> str:
    tool_names = ",".join(dict.fromkeys(t["name"] for t in tool_trace))[:255] or None
    sources = dict.fromkeys(
        str(item["chunkId"]) for b in blocks if b["type"] in {"citation_list", "citation"}
        for item in (b.get("items") if b["type"] == "citation_list" else [b])
    )
    draft_requests = [
        draft_store.request_id(b["confirmToken"]) for b in blocks
        if b["type"] == "draft" and b.get("confirmToken")
    ]
    result = json.dumps({
        "tools": [{"name": t["name"], "status": t["status"]} for t in tool_trace],
        "draftRequests": draft_requests,
        "memory": memory or {},
    }, ensure_ascii=False)
    audit_id = int(time.time() * 1000) * 100000 + secrets.randbelow(100000)
    args = (audit_id, event_key, session_id, user_id, dept_id, _text(question),
            intent[:255], tool_names, result, _text(answer) or None,
            ",".join(sources)[:500] or None, latency_ms, token_in, token_out)
    for attempt in range(3):
        try:
            # 重试复用事件号。写入成功后连接中断时，重复提交只读取原行。
            with db.cursor() as cur:
                cur.execute(
                    """
                    insert into ai_audit_log
                        (id, event_key, session_id, user_id, dept_id, question, intent, tool_name,
                         tool_result, answer, hit_docs, latency_ms, token_in, token_out, create_time)
                    values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
                    on duplicate key update id = id
                    """,
                    args,
                )
                cur.execute("select id from ai_audit_log where event_key = %s", (event_key,))
                row = cur.fetchone()
                if row:
                    return str(row["id"])
            # 极低概率的主键撞号。换主键，事件号保持稳定。
            args = (int(time.time() * 1000) * 100000 + secrets.randbelow(100000), *args[1:])
        except pymysql.OperationalError as exc:
            if exc.args[0] not in _RETRYABLE or attempt == 2:
                raise
            time.sleep(0.1 * (attempt + 1))
    raise RuntimeError("无法登记审计事件")


def history(session_id: str, user_id: int) -> list[dict]:
    rows = db.query(
        """
        select id, question, answer
        from ai_audit_log
        where session_id = %s and user_id = %s and answer is not null and answer <> ''
          and coalesce(intent, '') <> 'cancelled'
        order by create_time desc, id desc limit %s
        """,
        (session_id, user_id, _HISTORY_TURNS),
    )
    messages = []
    for row in reversed(rows):
        messages.extend((
            {"role": "user", "content": _text(row["question"])},
            {"role": "assistant", "content": _text(row["answer"]), "auditId": str(row["id"])},
        ))
    return messages


def memory(session_id: str, user_id: int) -> dict:
    """只读取同一用户会话中由工具确认的对象，草稿汇率仅承接上一轮。"""
    rows = db.query(
        """
        select tool_result
        from ai_audit_log
        where session_id = %s and user_id = %s and answer is not null and answer <> ''
          and coalesce(intent, '') <> 'cancelled'
        order by create_time desc, id desc limit %s
        """,
        (session_id, user_id, _HISTORY_TURNS),
    )
    current: dict = {}
    for index, row in enumerate(rows):
        try:
            data = json.loads(row["tool_result"] or "{}")
        except (TypeError, ValueError):
            continue
        checked = data.get("memory") if isinstance(data, dict) else None
        if not isinstance(checked, dict):
            continue
        for key in ("orderNumbers", "item", "supplier"):
            if key in checked:
                current.setdefault(key, checked[key])
        if index == 0 and checked.get("pendingDraft"):
            current["pendingDraft"] = checked["pendingDraft"]
    return current


def draft_is_audited(event_key: str, user_id: int, request_id: str) -> bool:
    rows = db.query("select tool_result from ai_audit_log where event_key = %s and user_id = %s and answer is not null",
                    (event_key, user_id))
    return bool(rows and request_id in json.loads(rows[0]["tool_result"] or "{}").get("draftRequests", []))


def entries(session_id: str, user_id: int | None) -> list[dict]:
    chat_scope = " and user_id = %s" if user_id is not None else ""
    order_scope = " and r.user_id = %s" if user_id is not None else ""
    args = (session_id, user_id) if user_id is not None else (session_id,)
    rows = db.query(
        f"""
        select cast(id as char) as id, session_id, cast(user_id as char) as user_id,
               case when intent = 'cancelled' then 'cancelled' else 'chat' end as event,
               question, intent, tool_name, hit_docs, latency_ms, token_in, token_out,
               is_denied, null as order_id, null as order_no, null as exchange_rate, create_time
        from ai_audit_log where session_id = %s{chat_scope}
        union all
        select concat('po-', cast(o.id as char)), r.assistant_session_id, cast(r.user_id as char),
               'confirmed', '人工确认采购草稿', 'confirm_purchase_order', null, null, null, 0, 0,
               '0', cast(o.id as char), o.order_no, o.exchange_rate, r.confirmed_at
        from erp_po_create_request r join po_order o on o.id = r.order_id
        where r.assistant_session_id = %s and r.confirmed_at is not null{order_scope}
        order by create_time desc, id desc limit 50
        """,
        (*args, *args),
    )
    for row in rows:
        row["question"] = _text(row["question"])
    return rows
