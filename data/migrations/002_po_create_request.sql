-- 新建采购单的请求登记，与采购订单在同一事务提交。
CREATE TABLE IF NOT EXISTS erp_po_create_request (
    request_id   CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    user_id      BIGINT NOT NULL,
    payload_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    order_id     BIGINT DEFAULT NULL,
    PRIMARY KEY (request_id)
) ENGINE=InnoDB COMMENT='采购建单请求';
