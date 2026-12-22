"""回归工作台取证、工具参数和会话承接，无需访问 ERP 或模型服务。"""
from datetime import date
import unittest
from unittest.mock import patch

from app import agent, audit, grounding, routing, tools

ORDER = "PO20261018000002"
OTHER = "PO20261018000001"
TODAY = date(2026, 12, 22)


def order_payload(number):
    return {
        "matchedBy": "exact", "items": [],
        "order": {"orderNo": number, "statusLabel": "已审核", "currency": "USD",
                  "totalAmount": "7200.00", "exchangeRate": "7.120000", "amountBase": "51264.00",
                  "expectDate": "2026-11-05T00:00:00"},
    }


class GroundingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ctx = tools.ToolContext("test", 1, "test", "event")
        self.dispatch = self.enterContext(patch.object(agent.tools, "dispatch", autospec=True))
        self.model = self.enterContext(patch.object(agent.llm, "chat", autospec=True))
        self.enterContext(patch.object(agent.config, "llm_enabled", return_value=True))

    async def answer(self, question, memory=None):
        return await agent.run(self.ctx.session_id, question, self.ctx, memory)

    async def test_tools_ground_each_number_in_a_multi_order_reply(self):
        self.dispatch.side_effect = [order_payload(ORDER), order_payload(OTHER)]
        outcome = await self.answer(f"比较 {ORDER} 和 {OTHER} 的金额")
        self.assertEqual(outcome["_memory"]["orderNumbers"], [ORDER, OTHER])
        for fact in (ORDER, OTHER, "USD 7200.00", "51264.00 元人民币", "7.12", "2026-11-05"):
            self.assertIn(fact, outcome["reply"])
        result = await self.answer("那张单的汇率呢？", outcome["_memory"])
        self.assertIn("请提供完整单号", result["reply"])
        self.assertEqual(self.dispatch.await_count, 2)
        self.model.assert_not_awaited()

    async def test_fuzzy_order_does_not_replace_verified_context_with_a_candidate(self):
        self.dispatch.return_value = {"matchedBy": "fuzzy", "candidates": [{"orderNo": OTHER}]}
        outcome = await self.answer("查采购单 PO2026", {"orderNumbers": [ORDER]})
        self.assertEqual(outcome["_memory"]["orderNumbers"], [])
        self.assertIn("候选", outcome["reply"])
        result = await self.answer("这张单原币多少？", outcome["_memory"])
        self.assertIn("请提供完整单号", result["reply"])
        self.dispatch.assert_awaited_once()

    async def test_rejects_unmentioned_model_parameters_and_free_text(self):
        self.model.return_value = {
            "content": "供应商的账期是 999 天。",
            "tool_calls": [{"name": "get_supplier_profile", "arguments": {"supplier_id": 9999}}],
        }
        outcome = await self.answer("请查询蓝峰贸易的供应商账期。")
        self.assertNotIn("999", outcome["reply"])
        self.assertIn("供应商完整名称", outcome["reply"])
        self.dispatch.assert_not_awaited()
        self.assertTrue(outcome["trace"]["modelUsed"])

    async def test_validated_supplier_name_uses_actual_tool_result(self):
        self.model.return_value = {
            "content": "账期是 999 天。",
            "tool_calls": [{"name": "get_supplier_profile", "arguments": {"keyword": "蓝峰贸易"}}],
        }
        self.dispatch.return_value = {
            "supplier": {"id": 42, "supplierName": "蓝峰贸易", "currency": "USD", "paymentDays": 30},
            "order_count": None,
        }
        outcome = await self.answer("请查询蓝峰贸易的供应商账期。")
        self.assertIn("账期 30 天", outcome["reply"])
        self.assertNotIn("999", outcome["reply"])
        self.assertEqual(outcome["_memory"]["supplier"], {"id": 42})

    async def test_stale_clause_only_appears_as_candidate(self):
        self.dispatch.side_effect = [
            {"hits": [{"chunk_id": 17, "doc_id": 12, "doc_title": "采购管理制度", "clause_no": "第五条",
                       "clause_path": "第五条", "title": "请购与审批", "page_no": 2, "anchor": "c5",
                       "snippet": "须经分管副总经理审批", "matched_terms": 4, "score": 5.1, "confidence": "strong"}]},
            tools.ToolError("未找到条款块 17"),
        ]
        outcome = await self.answer("采购制度里超过五万元由谁审批？")
        self.assertIn("未找到直接依据", outcome["reply"])
        self.assertNotIn("副总经理", outcome["reply"])
        self.assertEqual([b["type"] for b in outcome["blocks"]], ["candidate_list"])
        self.model.assert_not_awaited()

    async def test_live_rate_never_uses_past_order_or_a_model_guess(self):
        outcome = await self.answer("今天美元兑人民币汇率是多少？", {"orderNumbers": [ORDER]})
        self.assertIn("没有实时外汇行情", outcome["reply"])
        self.assertNotIn("7.12", outcome["reply"])
        self.model.assert_not_awaited()
        self.dispatch.assert_not_awaited()


class InputAndMemoryTests(unittest.TestCase):
    def test_preserves_inventory_warehouse_on_followup(self):
        plan = routing.route("这物料还有多少库存？", {"item": {"id": 1000001, "warehouseId": 2000001}}, TODAY)
        self.assertEqual(plan.calls, (("query_stock", {"item_id": 1000001, "warehouse_id": 2000001}),))

    def test_rejects_ambiguous_draft_prices_and_months(self):
        plan = routing.route("上个月和 2026 年 10 月采购金额是多少？", {}, TODAY)
        self.assertEqual(plan.kind, "clarify")
        for price in ("12.50 或 13.50", "1,250.5", "8e2"):
            draft = f"生成采购草稿：供应商 3000002，物料 1000001，数量 20，单价 {price}"
            plan = routing.route(draft, {}, TODAY)
            self.assertEqual(plan.kind, "draft_details")

    def test_memory_ignores_old_answers_and_only_resumes_latest_pending_draft(self):
        rows = [
            {"tool_result": '{"memory":{"pendingDraft":null,"orderNumbers":[]}}'},
            {"tool_result": '{"memory":{"orderNumbers":["PO2026"],"pendingDraft":{"supplier_id":7}}}'},
            {"tool_result": '{"tools":[]}'},
        ]
        with patch.object(audit.db, "query", return_value=rows) as query:
            self.assertEqual(audit.memory("session", 1), {"orderNumbers": []})
        self.assertEqual(query.call_args.args[1][:2], ("session", 1))

    def test_preserves_currency_precision(self):
        self.assertEqual(grounding.amount_text("99999999999999.1234"), "99999999999999.1234")
        self.assertEqual(grounding.stock_quantities({"unit": "箱", "exactTotals": {
            "qtyTotal": "18.2345", "lockedTotal": "0.2345", "availableTotal": "18.0000",
        }}), ["18.2345 箱", "0.2345 箱", "18 箱"])
