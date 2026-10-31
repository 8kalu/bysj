USE `ry-erp`;

SELECT 'md_item' AS tbl, COUNT(*) AS cnt FROM md_item
UNION ALL SELECT 'md_supplier', COUNT(*) FROM md_supplier
UNION ALL SELECT 'md_warehouse', COUNT(*) FROM md_warehouse
UNION ALL SELECT 'inv_stock', COUNT(*) FROM inv_stock
UNION ALL SELECT 'inv_stock_log', COUNT(*) FROM inv_stock_log
UNION ALL SELECT 'po_order', COUNT(*) FROM po_order
UNION ALL SELECT 'po_order_item', COUNT(*) FROM po_order_item
UNION ALL SELECT 'po_receipt', COUNT(*) FROM po_receipt
UNION ALL SELECT 'po_receipt_item', COUNT(*) FROM po_receipt_item;

SELECT order_no, status, total_amount, currency
FROM po_order ORDER BY create_time DESC;

SELECT COUNT(*) AS mismatch FROM (
    SELECT s.id
    FROM inv_stock s
    LEFT JOIN (SELECT item_id, warehouse_id, batch_no, SUM(change_qty) AS total
               FROM inv_stock_log GROUP BY item_id, warehouse_id, batch_no) l
      ON l.item_id = s.item_id AND l.warehouse_id = s.warehouse_id AND l.batch_no = s.batch_no
    WHERE s.qty <> IFNULL(l.total, 0)
) t;
