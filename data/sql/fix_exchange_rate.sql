-- M2-3 双币收口：修正外币订单的历史脏汇率
-- 依据 docs/需求基线.md §4「按 7.12 重算 amount_base」与 §10「汇率录入时手填」。
-- 根因（2026-11-10 实测）：md_customer 全部为外币，SalesOrderService 按客户档案带出币种，
--   exchangeRate 缺省为 1；且 so 页面原本没有汇率输入框 → 18 张销售单全是 USD + rate=1。
-- 只修 USD 单；EUR/GBP 单不在此脚本范围内（当前库无此类历史脏数据）。
-- 幂等：只命中 exchange_rate = 1 的行，修完重复执行不会再改动。
-- 执行后验收：python scripts/erp_currency_check.py

UPDATE po_order
   SET exchange_rate = 7.120000,
       amount_base = ROUND(total_amount * 7.120000, 4)
 WHERE currency = 'USD' AND exchange_rate = 1;

UPDATE so_order
   SET exchange_rate = 7.120000,
       amount_base = ROUND(total_amount * 7.120000, 4)
 WHERE currency = 'USD' AND exchange_rate = 1;

-- 验证：金额口径一致性 + 外币 rate=1 残留
SELECT 'po_order' AS tbl,
       COUNT(*) AS total,
       COALESCE(SUM(ABS(amount_base - ROUND(total_amount * exchange_rate, 4)) > 0.01), 0) AS amount_mismatch,
       COALESCE(SUM(currency <> 'CNY' AND exchange_rate = 1), 0) AS flat_rate_left
  FROM po_order
UNION ALL
SELECT 'so_order',
       COUNT(*),
       COALESCE(SUM(ABS(amount_base - ROUND(total_amount * exchange_rate, 4)) > 0.01), 0),
       COALESCE(SUM(currency <> 'CNY' AND exchange_rate = 1), 0)
  FROM so_order;
