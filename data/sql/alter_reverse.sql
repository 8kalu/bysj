-- M2-03 单据红冲 + 成本预留 + 无单收发货
-- 幂等：列已存在则跳过；order_id 已是可空则跳过
USE `ry-erp`;

DROP PROCEDURE IF EXISTS add_col_if_missing;
DELIMITER $$
CREATE PROCEDURE add_col_if_missing(IN tbl VARCHAR(64), IN col VARCHAR(64), IN ddl VARCHAR(255))
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema = DATABASE() AND table_name = tbl AND column_name = col) THEN
        SET @s = CONCAT('ALTER TABLE `', tbl, '` ADD COLUMN ', ddl);
        PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
    END IF;
END$$

DROP PROCEDURE IF EXISTS make_nullable;
CREATE PROCEDURE make_nullable(IN tbl VARCHAR(64), IN col VARCHAR(64), IN coltype VARCHAR(64))
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = DATABASE() AND table_name = tbl AND column_name = col
                 AND is_nullable = 'NO') THEN
        SET @s = CONCAT('ALTER TABLE `', tbl, '` MODIFY COLUMN `', col, '` ', coltype, ' NULL');
        PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
    END IF;
END$$
DELIMITER ;

-- 红冲留痕
CALL add_col_if_missing('po_receipt', 'reverse_time',   '`reverse_time` datetime NULL COMMENT ''红冲时间''');
CALL add_col_if_missing('po_receipt', 'reverse_by',     '`reverse_by` bigint NULL COMMENT ''红冲人''');
CALL add_col_if_missing('po_receipt', 'reverse_reason', '`reverse_reason` varchar(255) NULL COMMENT ''红冲说明''');
CALL add_col_if_missing('po_receipt', 'reverse_type',   '`reverse_type` varchar(16) NULL COMMENT ''MISTAKE 纠正错误 / RETURN 客户退货''');

CALL add_col_if_missing('so_shipment', 'reverse_time',   '`reverse_time` datetime NULL COMMENT ''红冲时间''');
CALL add_col_if_missing('so_shipment', 'reverse_by',     '`reverse_by` bigint NULL COMMENT ''红冲人''');
CALL add_col_if_missing('so_shipment', 'reverse_reason', '`reverse_reason` varchar(255) NULL COMMENT ''红冲说明''');
CALL add_col_if_missing('so_shipment', 'reverse_type',   '`reverse_type` varchar(16) NULL COMMENT ''MISTAKE 纠正错误 / RETURN 客户退货''');

-- 成本预留（D22）
CALL add_col_if_missing('inv_stock_log', 'unit_cost', '`unit_cost` decimal(18,6) NULL COMMENT ''本次变动单价（成本预留）''');
CALL add_col_if_missing('inv_stock_log', 'amount',    '`amount` decimal(18,2) NULL COMMENT ''本次变动金额（成本预留）''');

-- 无单收发货：订单关联可空
CALL make_nullable('po_receipt', 'order_id', 'bigint');
CALL make_nullable('so_shipment', 'order_id', 'bigint');

DROP PROCEDURE add_col_if_missing;
DROP PROCEDURE make_nullable;

SELECT table_name, column_name, is_nullable, column_type
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND ((table_name IN ('po_receipt','so_shipment') AND column_name IN ('order_id','reverse_time','reverse_by','reverse_reason','reverse_type'))
    OR (table_name = 'inv_stock_log' AND column_name IN ('unit_cost','amount')))
ORDER BY table_name, ordinal_position;
