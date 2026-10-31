-- 主数据补充：地址与税号（打印对外单据必需）
-- 幂等：列已存在则跳过
USE `ry-erp`;

DROP PROCEDURE IF EXISTS add_col_if_missing;
DELIMITER $$
CREATE PROCEDURE add_col_if_missing(IN tbl VARCHAR(64), IN col VARCHAR(64), IN ddl VARCHAR(255))
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema = DATABASE() AND table_name = tbl AND column_name = col) THEN
        SET @s = CONCAT('ALTER TABLE `', tbl, '` ADD COLUMN ', ddl);
        PREPARE stmt FROM @s;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END$$
DELIMITER ;

CALL add_col_if_missing('md_customer', 'address',
    '`address` varchar(255) NULL COMMENT ''收货地址'' AFTER `email`');
CALL add_col_if_missing('md_customer', 'tax_no',
    '`tax_no` varchar(64) NULL COMMENT ''税号/VAT'' AFTER `country`');
CALL add_col_if_missing('md_supplier', 'address',
    '`address` varchar(255) NULL COMMENT ''供应商地址'' AFTER `email`');
CALL add_col_if_missing('md_supplier', 'tax_no',
    '`tax_no` varchar(64) NULL COMMENT ''税号'' AFTER `country`');
CALL add_col_if_missing('md_warehouse', 'address',
    '`address` varchar(255) NULL COMMENT ''仓库地址'' AFTER `warehouse_name`');

DROP PROCEDURE add_col_if_missing;

SELECT table_name, column_name, column_type, column_comment
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND column_name IN ('address', 'tax_no')
  AND table_name IN ('md_customer', 'md_supplier', 'md_warehouse')
ORDER BY table_name, ordinal_position;
