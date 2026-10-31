-- =============================================================
-- ERP 种子数据（可重复执行）
-- 依赖：erp_schema.sql 已导入
-- 执行：mysql -uroot --default-character-set=utf8mb4 ry-vue -e "source seed_master.sql"
-- =============================================================

USE `ry-erp`;

-- -------------------------------------------------------------
-- 0. 清空业务数据（仅业务表，不动 sys_*）
-- -------------------------------------------------------------
DELETE FROM inv_stock_log;
DELETE FROM inv_stock;
DELETE FROM po_receipt_item;
DELETE FROM po_receipt;
DELETE FROM po_order_item;
DELETE FROM po_order;
DELETE FROM md_item;
DELETE FROM md_supplier;
DELETE FROM md_warehouse;

-- -------------------------------------------------------------
-- 1. 物料 200 条（ID 1000001 ~ 1000200）
-- -------------------------------------------------------------
INSERT INTO md_item (id, item_code, item_name, spec, unit, category, safety_stock, standard_price,
                     hs_code, origin_country, weight, volume, status, del_flag, create_time, create_by)
WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 200)
SELECT 1000000 + n,
       CONCAT('ITM', LPAD(n, 4, '0')),
       CONCAT('测试物料', LPAD(n, 3, '0')),
       CONCAT('规格-', n),
       ELT(1 + MOD(n, 4), '件', '个', '箱', '千克'),
       ELT(1 + MOD(n, 5), '五金', '电子', '包装', '化工', '办公'),
       ROUND(50 + n * 2.5, 2),
       ROUND(5 + MOD(n, 100) * 1.7, 2),
       CONCAT('84', LPAD(MOD(n, 10000), 8, '0')),
       'CN',
       ROUND(0.2 + MOD(n, 10) * 0.15, 3),
       ROUND(0.001 + MOD(n, 20) * 0.0005, 6),
       '0', '0', NOW(), 1
FROM seq;

-- -------------------------------------------------------------
-- 2. 供应商 50 条（ID 3000001 ~ 3000050，含跨境供应商）
-- -------------------------------------------------------------
INSERT INTO md_supplier (id, supplier_code, supplier_name, contact, phone, email, level,
                         payment_days, country, currency, status, del_flag, create_time, create_by)
WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 50)
SELECT 3000000 + n,
       CONCAT('SUP', LPAD(n, 3, '0')),
       CONCAT('供应商', LPAD(n, 3, '0')),
       CONCAT('联系人', n),
       CONCAT('138', LPAD(n, 8, '0')),
       CONCAT('sup', n, '@example.com'),
       ELT(1 + MOD(n, 3), 'A', 'B', 'C'),
       ELT(1 + MOD(n, 4), 30, 45, 60, 90),
       ELT(1 + MOD(n, 3), 'CN', 'CN', 'US'),
       ELT(1 + MOD(n, 3), 'CNY', 'CNY', 'USD'),
       '0', '0', NOW(), 1
FROM seq;

-- -------------------------------------------------------------
-- 3. 仓库 5 个（国内 3 + 海外 2）
-- -------------------------------------------------------------
INSERT INTO md_warehouse (id, warehouse_code, warehouse_name, warehouse_type, country,
                          address, status, del_flag, create_time, create_by) VALUES
(2000001, 'WH-CN-01', '深圳中心仓',   '1', 'CN', '深圳市宝安区', '0', '0', NOW(), 1),
(2000002, 'WH-CN-02', '义乌集货仓',   '1', 'CN', '金华市义乌市', '0', '0', NOW(), 1),
(2000003, 'WH-CN-03', '广州中转仓',   '1', 'CN', '广州市白云区', '0', '0', NOW(), 1),
(2000004, 'WH-US-01', '洛杉矶海外仓', '2', 'US', 'Los Angeles, CA', '0', '0', NOW(), 1),
(2000005, 'WH-DE-01', '法兰克福海外仓', '2', 'DE', 'Frankfurt', '0', '0', NOW(), 1);

-- -------------------------------------------------------------
-- 4. 初始库存 + 对应流水（保证账实一致）
-- -------------------------------------------------------------
INSERT INTO inv_stock (id, item_id, warehouse_id, batch_no, qty, locked_qty,
                       create_time, create_by, update_time, update_by)
WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 200)
SELECT 4000000 + n, 1000000 + n, 2000001, '-', 100 + n * 3, 0, NOW(), 1, NOW(), 1
FROM seq;

INSERT INTO inv_stock_log (id, item_id, warehouse_id, batch_no, biz_type, biz_no,
                           change_qty, before_qty, after_qty, operator_id,
                           create_time, create_by)
WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 200)
SELECT 5000000 + n, 1000000 + n, 2000001, '-', 'ADJUST', 'INIT',
       100 + n * 3, 0, 100 + n * 3, 1, NOW(), 1
FROM seq;

-- -------------------------------------------------------------
-- 5. 示例采购订单
-- -------------------------------------------------------------
-- 订单 1：草稿
INSERT INTO po_order (id, order_no, supplier_id, order_date, expect_date, status,
                      total_qty, total_amount, currency, exchange_rate, amount_base,
                      del_flag, create_time, create_by, remark) VALUES
(6000001, 'PO20261018000001', 3000001, '2026-10-15', '2026-10-30', '0',
 800, 3600.0000, 'CNY', 1.000000, 3600.0000, '0', NOW(), 1, '跨境首批备货');

INSERT INTO po_order_item (id, order_id, line_no, item_id, qty, price, amount, expect_date, received_qty,
                           create_time, create_by) VALUES
(6100001, 6000001, 1, 1000001, 500, 5.0000, 2500.0000, '2026-10-28', 0, NOW(), 1),
(6100002, 6000001, 2, 1000002, 300, 3.6667, 1100.0000, '2026-10-30', 0, NOW(), 1);

-- 订单 2：已审核（可入库）
INSERT INTO po_order (id, order_no, supplier_id, order_date, expect_date, status,
                      total_qty, total_amount, currency, exchange_rate, amount_base,
                      del_flag, create_time, create_by, auditor_id, audit_time, remark) VALUES
(6000002, 'PO20261018000002', 3000004, '2026-10-16', '2026-11-05', '1',
 1200, 7200.0000, 'USD', 7.120000, 51264.0000, '0', NOW(), 1, 1, NOW(), '海外仓补货');

INSERT INTO po_order_item (id, order_id, line_no, item_id, qty, price, amount, expect_date, received_qty,
                           create_time, create_by) VALUES
(6100003, 6000002, 1, 1000010, 700, 6.0000, 4200.0000, '2026-11-01', 0, NOW(), 1),
(6100004, 6000002, 2, 1000011, 500, 6.0000, 3000.0000, '2026-11-05', 0, NOW(), 1);

-- -------------------------------------------------------------
-- 6. 校验
-- -------------------------------------------------------------
SELECT 'md_item' AS tbl, COUNT(*) AS cnt FROM md_item
UNION ALL SELECT 'md_supplier', COUNT(*) FROM md_supplier
UNION ALL SELECT 'md_warehouse', COUNT(*) FROM md_warehouse
UNION ALL SELECT 'inv_stock', COUNT(*) FROM inv_stock
UNION ALL SELECT 'inv_stock_log', COUNT(*) FROM inv_stock_log
UNION ALL SELECT 'po_order', COUNT(*) FROM po_order
UNION ALL SELECT 'po_order_item', COUNT(*) FROM po_order_item;

-- 库存对账：应为 0
SELECT COUNT(*) AS mismatch_cnt FROM (
    SELECT s.id
    FROM inv_stock s
    LEFT JOIN (
        SELECT item_id, warehouse_id, batch_no, SUM(change_qty) AS total
        FROM inv_stock_log GROUP BY item_id, warehouse_id, batch_no
    ) l ON l.item_id = s.item_id AND l.warehouse_id = s.warehouse_id AND l.batch_no = s.batch_no
    WHERE s.qty <> IFNULL(l.total, 0)
) t;
