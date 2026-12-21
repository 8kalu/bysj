-- =============================================================
-- Sprint 1：销售订单与出库
--   md_customer     客户主数据
--   so_order        销售订单
--   so_order_item   销售订单明细
--   so_shipment     出库单
--   so_shipment_item 出库单明细
--   v_inv_available 可用量视图（不建表）
--   + inv_stock_log 增加 change_locked 列（锁定变动量）
--
-- 执行：mysql -uroot --default-character-set=utf8mb4 ry-erp -e "source so_schema.sql"
-- 幂等：表用 create if not exists，列用 information_schema 判断后添加
-- =============================================================

USE `ry-erp`;

-- -------------------------------------------------------------
-- 0. 库存流水补两列：区分"物理库存变动"和"锁定变动"
--    老数据 change_locked 默认 0，不影响既有对账 SQL
-- -------------------------------------------------------------
SET @c1 := (SELECT COUNT(*) FROM information_schema.columns
            WHERE table_schema = DATABASE() AND table_name = 'inv_stock_log' AND column_name = 'change_locked');
SET @s1 := IF(@c1 = 0,
    'ALTER TABLE inv_stock_log ADD COLUMN change_locked DECIMAL(18,4) NOT NULL DEFAULT 0 COMMENT ''锁定变动量（正锁定 负释放）'' AFTER change_qty',
    'DO 0');
PREPARE stmt1 FROM @s1; EXECUTE stmt1; DEALLOCATE PREPARE stmt1;

SET @c2 := (SELECT COUNT(*) FROM information_schema.columns
            WHERE table_schema = DATABASE() AND table_name = 'inv_stock_log' AND column_name = 'before_locked');
SET @s2 := IF(@c2 = 0,
    'ALTER TABLE inv_stock_log ADD COLUMN before_locked DECIMAL(18,4) NOT NULL DEFAULT 0 COMMENT ''变动前锁定量'' AFTER after_qty',
    'DO 0');
PREPARE stmt2 FROM @s2; EXECUTE stmt2; DEALLOCATE PREPARE stmt2;

-- -------------------------------------------------------------
-- 1. 客户主数据
-- -------------------------------------------------------------
create table if not exists md_customer (
    id                bigint(20)    not null                comment '主键',
    customer_code     varchar(32)   not null                comment '客户编码',
    customer_name     varchar(128)  not null                comment '客户名称',
    contact           varchar(64)   default null            comment '联系人',
    phone             varchar(32)   default null            comment '联系电话',
    email             varchar(128)  default null            comment '邮箱',
    address           varchar(255)  default null            comment '收货地址',
    country           varchar(8)    default null            comment '国家代码',
    tax_no            varchar(64)   default null            comment '税号/VAT',
    currency          varchar(8)    default 'USD'           comment '结算币种',
    platform          varchar(32)   default null            comment '来源平台（AMZ/SHOPEE/TIKTOK/WEB）',
    platform_account  varchar(128)  default null            comment '平台店铺账号',
    credit_days       int           default 0               comment '账期(天)',
    level             char(1)       default 'C'             comment '等级（A/B/C）',
    status            char(1)       default '0'             comment '状态（0正常 1停用）',
    del_flag          char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept       bigint(20)    default null            comment '创建部门',
    create_by         bigint(20)    default null            comment '创建者',
    create_time       datetime      default null            comment '创建时间',
    update_by         bigint(20)    default null            comment '更新者',
    update_time       datetime      default null            comment '更新时间',
    remark            varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_md_customer_code (customer_code),
    key idx_md_customer_name (customer_name),
    key idx_md_customer_platform (platform)
) engine=innodb comment = '客户主数据';

-- -------------------------------------------------------------
-- 2. 销售订单
-- 状态机与采购单对齐：0草稿 1已审核 2部分发货 3全部发货 4已关闭
-- -------------------------------------------------------------
create table if not exists so_order (
    id                bigint(20)    not null                comment '主键',
    order_no          varchar(32)   not null                comment '销售订单号',
    customer_id       bigint(20)    not null                comment '客户ID',
    warehouse_id      bigint(20)    not null                comment '发货仓库ID（整单单仓）',
    order_date        date          not null                comment '下单日期',
    expect_date       date          default null            comment '期望发货日期',
    platform_order_no varchar(64)   default null            comment '平台订单号（导入用）',
    status            char(1)       not null default '0'    comment '状态（0草稿 1已审核 2部分发货 3全部发货 4已关闭）',
    total_qty         decimal(18,4) default 0               comment '总数量',
    total_amount      decimal(18,4) default 0               comment '总金额（原币）',
    currency          varchar(8)    default 'USD'           comment '币种',
    exchange_rate     decimal(18,6) default 1               comment '汇率（对本位币）',
    amount_base       decimal(18,4) default 0               comment '本币金额',
    auditor_id        bigint(20)    default null            comment '审核人',
    audit_time        datetime      default null            comment '审核时间',
    close_time        datetime      default null            comment '关闭时间',
    del_flag          char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept       bigint(20)    default null            comment '创建部门',
    create_by         bigint(20)    default null            comment '创建者',
    create_time       datetime      default null            comment '创建时间',
    update_by         bigint(20)    default null            comment '更新者',
    update_time       datetime      default null            comment '更新时间',
    remark            varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_so_order_no (order_no),
    key idx_so_order_customer (customer_id),
    key idx_so_order_status (status),
    key idx_so_order_date (order_date),
    key idx_so_order_create_dept (create_dept)
) engine=innodb comment = '销售订单';

-- -------------------------------------------------------------
-- 3. 销售订单明细（shipped_qty 是钩稽字段）
-- -------------------------------------------------------------
create table if not exists so_order_item (
    id                bigint(20)    not null                comment '主键',
    order_id          bigint(20)    not null                comment '销售订单ID',
    line_no           int           not null default 1      comment '行号',
    item_id           bigint(20)    not null                comment '物料ID',
    qty               decimal(18,4) not null                comment '销售数量',
    price             decimal(18,4) not null default 0      comment '单价（原币）',
    amount            decimal(18,4) not null default 0      comment '金额（原币）',
    shipped_qty       decimal(18,4) not null default 0      comment '已发货数量（钩稽字段）',
    create_dept       bigint(20)    default null            comment '创建部门',
    create_by         bigint(20)    default null            comment '创建者',
    create_time       datetime      default null            comment '创建时间',
    update_by         bigint(20)    default null            comment '更新者',
    update_time       datetime      default null            comment '更新时间',
    primary key (id),
    key idx_so_item_order (order_id),
    key idx_so_item_item (item_id)
) engine=innodb comment = '销售订单明细';

-- -------------------------------------------------------------
-- 4. 出库单
-- -------------------------------------------------------------
create table if not exists so_shipment (
    id                bigint(20)    not null                comment '主键',
    shipment_no       varchar(32)   not null                comment '出库单号',
    order_id          bigint(20)    default null            comment '关联销售订单ID（无单出库为空）',
    warehouse_id      bigint(20)    not null                comment '发货仓库ID',
    shipment_date     date          not null                comment '出库日期',
    status            char(1)       not null default '0'    comment '状态（0草稿 1已过账）',
    tracking_no       varchar(64)   default null            comment '物流单号',
    logistics_channel varchar(64)   default null            comment '物流渠道',
    operator_id       bigint(20)    default null            comment '经办人',
    post_time         datetime      default null            comment '过账时间',
    reverse_time    datetime      default null            comment '红冲时间',
    reverse_by      bigint        default null            comment '红冲人',
    reverse_reason  varchar(255)  default null            comment '红冲说明',
    reverse_type    varchar(16)   default null            comment 'MISTAKE 纠正错误 / RETURN 客户退货',
    del_flag          char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept       bigint(20)    default null            comment '创建部门',
    create_by         bigint(20)    default null            comment '创建者',
    create_time       datetime      default null            comment '创建时间',
    update_by         bigint(20)    default null            comment '更新者',
    update_time       datetime      default null            comment '更新时间',
    remark            varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_so_shipment_no (shipment_no),
    key idx_so_shipment_order (order_id),
    key idx_so_shipment_status (status)
) engine=innodb comment = '销售出库单';

-- -------------------------------------------------------------
-- 5. 出库单明细（order_item_id 是钩稽关键）
-- -------------------------------------------------------------
create table if not exists so_shipment_item (
    id                bigint(20)    not null                comment '主键',
    shipment_id       bigint(20)    not null                comment '出库单ID',
    order_item_id     bigint(20)    default null            comment '关联销售订单明细ID（无单出库为空，M2-04 放开）',
    item_id           bigint(20)    not null                comment '物料ID',
    should_qty        decimal(18,4) not null default 0      comment '应发数量',
    real_qty          decimal(18,4) not null default 0      comment '实发数量',
    diff_reason       varchar(255)  default null            comment '差异原因',
    create_dept       bigint(20)    default null            comment '创建部门',
    create_by         bigint(20)    default null            comment '创建者',
    create_time       datetime      default null            comment '创建时间',
    update_by         bigint(20)    default null            comment '更新者',
    update_time       datetime      default null            comment '更新时间',
    primary key (id),
    key idx_so_sitem_shipment (shipment_id),
    key idx_so_sitem_order_item (order_item_id)
) engine=innodb comment = '销售出库单明细';

-- -------------------------------------------------------------
-- 6. 库存视图
--    v_inv_available     按 (物料, 仓库) 给出现货 / 锁定 / 可用
--    v_item_in_transit   按物料给在途（未入库采购量），不与库存行混在一起，
--                        否则同一物料多仓时会被重复计数
-- -------------------------------------------------------------
create or replace view v_inv_available as
select s.item_id,
       s.warehouse_id,
       s.batch_no,
       s.qty                     as qty,
       s.locked_qty              as locked_qty,
       (s.qty - s.locked_qty)    as available
from inv_stock s;

create or replace view v_item_in_transit as
select i.item_id,
       sum(i.qty - i.received_qty) as in_transit
from po_order_item i
join po_order o on o.id = i.order_id
where o.status in ('1', '2') and o.del_flag = '0'
group by i.item_id;

-- -------------------------------------------------------------
-- 7. 示例客户（5 条）
-- -------------------------------------------------------------
delete from md_customer where id between 8000001 and 8000009;
insert into md_customer (id, customer_code, customer_name, contact, phone, country, currency,
                         platform, platform_account, credit_days, level, status, del_flag,
                         create_time, create_by, remark) values
(8000001, 'CUS-AMZ-001', 'Amazon US 旗舰店',  'Alex',  '+1-415-555-0101', 'US', 'USD', 'AMZ',    'MyStore-US',  30, 'A', '0', '0', sysdate(), 1, '主力店铺'),
(8000002, 'CUS-AMZ-002', 'Amazon DE 店',      'Lukas', '+49-30-555-0102', 'DE', 'EUR', 'AMZ',    'MyStore-DE',  30, 'B', '0', '0', sysdate(), 1, null),
(8000003, 'CUS-SHP-001', 'Shopee 马来店',      'Ahmad', '+60-3-555-0103', 'MY', 'USD', 'SHOPEE', 'my-my-store', 15, 'B', '0', '0', sysdate(), 1, null),
(8000004, 'CUS-TTK-001', 'TikTok Shop 英国',   'Emma',  '+44-20-555-0104', 'GB', 'GBP', 'TIKTOK', 'uk-store',    15, 'C', '0', '0', sysdate(), 1, null),
(8000005, 'CUS-WEB-001', '独立站（Shopify）',  'Chris', '+1-650-555-0105', 'US', 'USD', 'WEB',    'myshop.myshopify.com', 0, 'B', '0', '0', sysdate(), 1, null);

-- -------------------------------------------------------------
-- 8. 校验
-- -------------------------------------------------------------
select 'md_customer' as tbl, count(*) as cnt from md_customer
union all select 'so_order', count(*) from so_order
union all select 'so_order_item', count(*) from so_order_item
union all select 'so_shipment', count(*) from so_shipment
union all select 'so_shipment_item', count(*) from so_shipment_item;

select count(*) as available_view_rows from v_inv_available;
select item_id, warehouse_id, qty, locked_qty, available
from v_inv_available where item_id = 1000001;
select item_id, in_transit from v_item_in_transit order by item_id limit 5;
