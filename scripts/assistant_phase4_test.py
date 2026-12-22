"""在 --demo 临时库验证 RAG 引用、多轮对话、手工确认与审计。"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import os
import uuid

import httpx

ERP = os.getenv("ERP_BASE_URL", "http://127.0.0.1:8080")
ASSISTANT = os.getenv("ERP_ASSISTANT_URL", "http://127.0.0.1:8000")
CLIENT_ID = os.getenv("ERP_CLIENT_ID", "e5cd7e4891bf95d1d19206ce24a7b32e")
DRAFT_QUESTION = "请生成采购草稿：供应商 3000002，物料 1000003，数量 20，单价 3.50。"


def sign_in(http: httpx.Client, username: str, password: str) -> str:
    result = http.post(ERP + "/auth/login", headers={"clientid": CLIENT_ID}, json={
        "clientId": CLIENT_ID, "grantType": "password", "username": username, "password": password,
    }).json()
    assert result["code"] == 200, f"演示账号 {username} 登录失败"
    return result["data"]["access_token"]


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def chat(http, token, session, question):
    response = http.post(ASSISTANT + "/chat", json={"token": token, "sessionId": session, "question": question})
    assert response.status_code == 200, response.text
    return response.json()


def events(response):
    for line in response.iter_lines():
        if line.startswith("data:"):
            yield json.loads(line[5:])


def main():
    with httpx.Client(timeout=40, trust_env=False) as http:
        admin = sign_in(http, "admin", "admin123")
        staff = sign_in(http, "test1", "666666")
        session = uuid.uuid4().hex

        def order_count():
            output = http.get(ERP + "/erp/po/list", params={"pageNum": 1, "pageSize": 1},
                              headers={**bearer(admin), "clientid": CLIENT_ID}).json()
            assert output["code"] == 200
            return int(output["data"]["total"])

        initial = order_count()
        first = chat(http, admin, session, DRAFT_QUESTION)
        assert "汇率" in first["reply"] and not any(b["type"] == "draft" for b in first["blocks"])
        assert order_count() == initial
        isolated = http.get(ASSISTANT + f"/sessions/{session}", headers=bearer(staff)).json()
        assert isolated["messages"] == []
        print("[OK] 首轮询问汇率，会话历史按用户隔离")

        with http.stream("POST", ASSISTANT + "/chat/stream", json={
            "token": admin, "sessionId": session, "question": "汇率 7.12",
        }) as stream:
            assert stream.status_code == 200, stream.status_code
            flow = list(events(stream))
        assert flow[0]["type"] == "meta" and flow[-1]["type"] == "done", [x["type"] for x in flow]
        assert all(e.get("block", {}).get("type") != "draft" for e in flow[:-1])
        draft = next(b for b in flow[-1]["blocks"] if b["type"] == "draft")
        assert order_count() == initial
        print("[OK] 第二轮复用供应商与明细，完成审计后返回草稿")

        request = {"token": admin, "draftToken": draft["confirmToken"], "exchangeRate": "7.15"}
        preview = http.post(ASSISTANT + "/draft/preview", json=request)
        assert preview.status_code == 200
        assert Decimal(preview.json()["amountBase"]) == Decimal("500.50") and order_count() == initial
        forbidden = http.post(ASSISTANT + "/draft/preview", json={**request, "token": staff})
        assert forbidden.status_code == 403
        print("[OK] 改汇率预览金额且订单数未变")

        with ThreadPoolExecutor(max_workers=4) as pool:
            confirmed = list(pool.map(lambda _: http.post(ASSISTANT + "/draft/confirm", json=request), range(4)))
        assert all(r.status_code == 200 for r in confirmed), [r.status_code for r in confirmed]
        result = confirmed[0].json()
        assert {r.json()["orderId"] for r in confirmed} == {result["orderId"]}
        assert result["orderNo"] and order_count() == initial + 1
        trace = http.get(ASSISTANT + f"/audit/{session}", headers=bearer(admin))
        assert trace.status_code == 200, trace.text
        rows = trace.json()["rows"]
        assert sum(r["event"] == "chat" for r in rows) == 2
        verified = [r for r in rows if r["event"] == "confirmed"]
        assert len(verified) == 1 and verified[0]["order_no"] == result["orderNo"]
        print("[OK] 四次确认只落一张订单，审计记录关联真实单号")

        link_session = uuid.uuid4().hex
        strong = chat(http, admin, link_session, "采购申请超过五万元需要谁审批？")
        chunk = next(b for b in strong["blocks"] if b["type"] == "citation_list")["items"][0]
        source = http.get(ASSISTANT + "/citations/" + str(chunk["chunkId"]), headers=bearer(admin))
        assert source.status_code == 200 and source.json()["clause_no"] == chunk["clauseNo"]
        assert source.json()["content"] in strong["reply"]
        weak = chat(http, admin, link_session, "商标注册的流程和费用是多少？")
        assert not any(b["type"] in ("citation", "citation_list") for b in weak["blocks"])
        assert "未找到直接依据" in weak["reply"]
        print("[OK] 强匹配可读原文，库外回答无引用")

        comparison = chat(http, admin, link_session, "制度和合同对逾期交货违约金的算法有什么区别？")
        clauses = next(b for b in comparison["blocks"] if b["type"] == "citation_list")["items"]
        assert {c["chunkId"] for c in clauses} == {7100004, 7100012}
        missing = chat(http, admin, link_session, "《不存在的采购框架合同》对逾期交货如何约定？")
        assert "未找到直接依据" in missing["reply"] and not any(b["type"] == "citation_list" for b in missing["blocks"])
        print("[OK] 制度与合同分别回读，指定资料查不到时说明缺口")

        amount = chat(http, admin, uuid.uuid4().hex, "2026年10月已审核待入库的采购金额是多少？")
        assert "元人民币" in amount["reply"]
        order_session = uuid.uuid4().hex
        order = chat(http, admin, order_session, "查询采购订单PO20261018000002原币金额")
        assert "USD 7200" in order["reply"] and "2026-11-05" in order["reply"]
        print("[OK] 本位币汇总与指定订单原币金额使用各自口径")

        followup = chat(http, admin, order_session, "这张单的汇率呢？")
        assert "订单汇率 7.12" in followup["reply"] and "_memory" not in followup
        other_user = chat(http, staff, order_session, "这张单的汇率呢？")
        assert "请提供完整单号" in other_user["reply"] and not other_user["trace"]["tools"]
        live_rate = chat(http, admin, order_session, "今天美元兑人民币汇率是多少？")
        assert "没有实时外汇行情" in live_rate["reply"] and not live_rate["trace"]["tools"]
        chat(http, admin, order_session, "查询 PO2026 的订单")
        unresolved = chat(http, admin, order_session, "这张单的汇率呢？")
        assert "请提供完整单号" in unresolved["reply"] and not unresolved["trace"]["tools"]
        print("[OK] 同一用户追问重新取数，库外汇率、其他用户及模糊单号均不会沿用订单")

        # 取消测试需要 ENABLE_DEBUG_TOOLS=1，以便稳定地在工具执行前停住。
        stopped_session = uuid.uuid4().hex
        with http.stream("POST", ASSISTANT + "/chat/stream", json={
            "token": admin, "sessionId": stopped_session, "question": DRAFT_QUESTION, "stepDelayMs": 1800,
        }) as stream:
            assert stream.status_code == 200
            pending = events(stream)
            meta = next(pending)
            assert meta["type"] == "meta"
            stop = http.post(ASSISTANT + "/chat/cancel", json={"token": admin, "runId": meta["runId"]})
            assert stop.status_code == 200
            end = list(pending)
        assert end[-1]["type"] == "cancelled" and all(e["type"] != "done" for e in end)
        restored = http.get(ASSISTANT + f"/sessions/{stopped_session}", headers=bearer(admin)).json()
        stopped = http.get(ASSISTANT + f"/audit/{stopped_session}", headers=bearer(admin)).json()
        assert restored["messages"] == [] and stopped["rows"][0]["event"] == "cancelled"
        assert order_count() == initial + 1
        print("[OK] 取消留下审计，问答历史不被污染，采购单数不变")


if __name__ == "__main__":
    main()
