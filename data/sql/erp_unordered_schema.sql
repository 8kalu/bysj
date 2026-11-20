-- M2-04 无单收发货：放开两张单据明细的订单行关联（D1 定案）
-- 背景：po_receipt.order_id / so_shipment.order_id 已可空，但明细 order_item_id 仍是 NOT NULL，
--       导致无单单据插不进明细。本脚本只放宽约束，不新增列、不改有单数据语义。
-- 幂等：MODIFY COLUMN 可重复执行；执行顺序无依赖。
-- 同步修改：data/schema/erp_schema.sql:225、data/schema/so_schema.sql:155（建库脚本定义）。

alter table po_receipt_item
    modify column order_item_id bigint(20) null comment '关联采购订单明细ID（无单入库为空）';

alter table so_shipment_item
    modify column order_item_id bigint(20) null comment '关联销售订单明细ID（无单出库为空）';
