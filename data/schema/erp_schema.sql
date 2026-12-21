-- =============================================================
-- 跨境 ERP 业务库建表脚本
-- 适用：已导入 RuoYi-Vue-Plus 6.x 基础表的 ry-erp
-- 约定：主键 bigint(20) 非自增（MyBatis-Plus 雪花 ID）
--       公共字段 create_dept/create_by/create_time/update_by/update_time
--       create table 不带库名，导入前先 USE `ry-erp`
-- 新库由 python deploy/init_db.py 初始化。
-- =============================================================

SET NAMES utf8mb4;

-- -------------------------------------------------------------
-- 1. 物料主数据
-- -------------------------------------------------------------
create table md_item (
    id              bigint(20)    not null                comment '主键',
    item_code       varchar(32)   not null                comment '物料编码',
    item_name       varchar(128)  not null                comment '物料名称',
    spec            varchar(128)  default null            comment '规格型号',
    unit            varchar(16)   default null            comment '计量单位',
    category        varchar(32)   default null            comment '物料类别',
    safety_stock    decimal(18,4) default 0               comment '安全库存',
    standard_price  decimal(18,4) default 0               comment '标准单价',
    hs_code         varchar(32)   default null            comment '海关HS编码',
    origin_country  varchar(8)    default 'CN'            comment '原产国代码',
    weight          decimal(12,4) default 0               comment '单件毛重(kg)',
    volume          decimal(12,6) default 0               comment '单件体积(m3)',
    status          char(1)       default '0'             comment '状态（0正常 1停用）',
    del_flag        char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    remark          varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_md_item_code (item_code),
    key idx_md_item_name (item_name),
    key idx_md_item_category (category)
) engine=innodb comment = '物料主数据';

-- -------------------------------------------------------------
-- 2. 供应商主数据
-- -------------------------------------------------------------
create table md_supplier (
    id              bigint(20)    not null                comment '主键',
    supplier_code   varchar(32)   not null                comment '供应商编码',
    supplier_name   varchar(128)  not null                comment '供应商名称',
    contact         varchar(64)   default null            comment '联系人',
    phone           varchar(32)   default null            comment '联系电话',
    email           varchar(128)  default null            comment '邮箱',
    address         varchar(255)  default null            comment '供应商地址',
    level           char(1)       default 'C'             comment '供应商等级（A/B/C）',
    payment_days    int           default 0               comment '账期(天)',
    country         varchar(8)    default 'CN'            comment '国家代码',
    tax_no          varchar(64)   default null            comment '税号',
    currency        varchar(8)    default 'CNY'           comment '结算币种',
    status          char(1)       default '0'             comment '状态（0正常 1停用）',
    del_flag        char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    remark          varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_md_supplier_code (supplier_code),
    key idx_md_supplier_name (supplier_name),
    key idx_md_supplier_level (level)
) engine=innodb comment = '供应商主数据';

-- -------------------------------------------------------------
-- 3. 仓库主数据
-- -------------------------------------------------------------
create table md_warehouse (
    id              bigint(20)    not null                comment '主键',
    warehouse_code  varchar(32)   not null                comment '仓库编码',
    warehouse_name  varchar(64)   not null                comment '仓库名称',
    warehouse_type  char(1)       default '1'             comment '仓库类型（1国内仓 2海外仓 3在途仓）',
    country         varchar(8)    default 'CN'            comment '所在国家代码',
    address         varchar(255)  default null            comment '地址',
    status          char(1)       default '0'             comment '状态（0正常 1停用）',
    del_flag        char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    remark          varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_md_warehouse_code (warehouse_code)
) engine=innodb comment = '仓库主数据';

-- -------------------------------------------------------------
-- 4. 库存余额（流水汇总结果，禁止直接改数字）
-- -------------------------------------------------------------
create table inv_stock (
    id              bigint(20)    not null                comment '主键',
    item_id         bigint(20)    not null                comment '物料ID',
    warehouse_id    bigint(20)    not null                comment '仓库ID',
    batch_no        varchar(64)   not null default '-'    comment '批次号',
    qty             decimal(18,4) not null default 0      comment '现有数量',
    locked_qty      decimal(18,4) not null default 0      comment '锁定数量',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    primary key (id),
    unique key uk_inv_stock (item_id, warehouse_id, batch_no),
    key idx_inv_stock_item (item_id)
) engine=innodb comment = '库存余额';

-- -------------------------------------------------------------
-- 5. 库存流水（唯一的库存变动凭证）
-- -------------------------------------------------------------
create table inv_stock_log (
    id              bigint(20)    not null                comment '主键',
    item_id         bigint(20)    not null                comment '物料ID',
    warehouse_id    bigint(20)    not null                comment '仓库ID',
    batch_no        varchar(64)   default '-'             comment '批次号',
    biz_type        varchar(32)   not null                comment '业务类型（PURCHASE_IN/SALE_OUT/ADJUST/TRANSFER）',
    biz_no          varchar(64)   default null            comment '业务单号',
    change_qty      decimal(18,4) not null                comment '变动数量（正入负出）',
    before_qty      decimal(18,4) not null default 0      comment '变动前数量',
    after_qty       decimal(18,4) not null default 0      comment '变动后数量',
    unit_cost       decimal(18,6) default null            comment '本次变动单价（成本预留）',
    amount          decimal(18,2) default null            comment '本次变动金额（成本预留）',
    operator_id     bigint(20)    default null            comment '操作人',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    primary key (id),
    key idx_inv_log_item (item_id, warehouse_id),
    key idx_inv_log_biz (biz_type, biz_no),
    key idx_inv_log_time (create_time)
) engine=innodb comment = '库存流水';

-- -------------------------------------------------------------
-- 6. 采购订单主表
-- 状态机：0草稿 → 1已审核 → 2部分入库 → 3全部入库 → 4已关闭
-- -------------------------------------------------------------
create table po_order (
    id              bigint(20)    not null                comment '主键',
    order_no        varchar(32)   not null                comment '采购订单号',
    supplier_id     bigint(20)    not null                comment '供应商ID',
    order_date      date          not null                comment '下单日期',
    expect_date     date          default null            comment '期望到货日期',
    status          char(1)       not null default '0'    comment '状态（0草稿 1已审核 2部分入库 3全部入库 4已关闭）',
    total_qty       decimal(18,4) default 0               comment '总数量',
    total_amount    decimal(18,4) default 0               comment '总金额（原币）',
    currency        varchar(8)    default 'CNY'           comment '币种',
    exchange_rate   decimal(18,6) default 1               comment '汇率（对本位币）',
    amount_base     decimal(18,4) default 0               comment '本币金额',
    auditor_id      bigint(20)    default null            comment '审核人',
    audit_time      datetime      default null            comment '审核时间',
    close_time      datetime      default null            comment '关闭时间',
    del_flag        char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    remark          varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_po_order_no (order_no),
    key idx_po_order_supplier (supplier_id),
    key idx_po_order_status (status),
    key idx_po_order_date (order_date),
    key idx_po_order_create_dept (create_dept)
) engine=innodb comment = '采购订单';

-- -------------------------------------------------------------
-- 7. 采购订单明细（received_qty 是钩稽字段）
-- -------------------------------------------------------------
create table po_order_item (
    id              bigint(20)    not null                comment '主键',
    order_id        bigint(20)    not null                comment '采购订单ID',
    line_no         int           not null default 1      comment '行号',
    item_id         bigint(20)    not null                comment '物料ID',
    qty             decimal(18,4) not null                comment '采购数量',
    price           decimal(18,4) not null default 0      comment '单价（原币）',
    amount          decimal(18,4) not null default 0      comment '金额（原币）',
    expect_date     date          default null            comment '行期望到货日期',
    received_qty    decimal(18,4) not null default 0      comment '已入库数量（钩稽字段）',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    primary key (id),
    key idx_po_item_order (order_id),
    key idx_po_item_item (item_id)
) engine=innodb comment = '采购订单明细';

-- -------------------------------------------------------------
-- 8. 入库单主表
-- -------------------------------------------------------------
create table po_receipt (
    id              bigint(20)    not null                comment '主键',
    receipt_no      varchar(32)   not null                comment '入库单号',
    order_id        bigint(20)    default null            comment '关联采购订单ID（无单入库为空）',
    warehouse_id    bigint(20)    not null                comment '收货仓库ID',
    receipt_date    date          not null                comment '入库日期',
    status          char(1)       not null default '0'    comment '状态（0草稿 1已过账）',
    operator_id     bigint(20)    default null            comment '经办人',
    post_time       datetime      default null            comment '过账时间',
    reverse_time    datetime      default null            comment '红冲时间',
    reverse_by      bigint        default null            comment '红冲人',
    reverse_reason  varchar(255)  default null            comment '红冲说明',
    reverse_type    varchar(16)   default null            comment 'MISTAKE 纠正错误 / RETURN 客户退货',
    del_flag        char(1)       default '0'             comment '删除标志（0存在 1删除）',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    remark          varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_po_receipt_no (receipt_no),
    key idx_po_receipt_order (order_id),
    key idx_po_receipt_status (status)
) engine=innodb comment = '采购入库单';

-- -------------------------------------------------------------
-- 9. 入库单明细（order_item_id 是钩稽关键）
-- -------------------------------------------------------------
create table po_receipt_item (
    id              bigint(20)    not null                comment '主键',
    receipt_id      bigint(20)    not null                comment '入库单ID',
    order_item_id   bigint(20)    default null            comment '关联采购订单明细ID（无单入库为空，M2-04 放开）',
    item_id         bigint(20)    not null                comment '物料ID',
    should_qty      decimal(18,4) not null default 0      comment '应收数量',
    real_qty        decimal(18,4) not null default 0      comment '实收数量',
    diff_reason     varchar(255)  default null            comment '差异原因',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    primary key (id),
    key idx_po_ritem_receipt (receipt_id),
    key idx_po_ritem_order_item (order_item_id)
) engine=innodb comment = '采购入库单明细';

-- -------------------------------------------------------------
-- 10. 智能助理审计日志
-- -------------------------------------------------------------
create table ai_audit_log (
    id              bigint(20)    not null                comment '主键',
    session_id      varchar(64)   not null                comment '会话ID',
    user_id         bigint(20)    default null            comment '提问用户',
    dept_id         bigint(20)    default null            comment '用户部门',
    question        text                                  comment '原始问题',
    rewritten_query text                                  comment '改写后的查询',
    intent          varchar(255)   default null            comment '意图（doc_qa/data_query/action/chitchat）',
    tool_name       varchar(255)   default null            comment '调用的工具名',
    tool_params     text                                  comment '工具入参（脱敏）',
    tool_result     text                                  comment '工具结果摘要',
    answer          text                                  comment '最终回答',
    hit_docs        varchar(500)  default null            comment '命中文档（逗号分隔）',
    latency_ms      int           default 0               comment '耗时(ms)',
    token_in        int           default 0               comment '输入token',
    token_out       int           default 0               comment '输出token',
    is_denied       char(1)       default '0'             comment '是否因权限被拒（0否 1是）',
    deny_reason     varchar(255)  default null            comment '拒绝原因',
    create_time     datetime      default null            comment '创建时间',
    primary key (id),
    key idx_ai_audit_session (session_id),
    key idx_ai_audit_user (user_id),
    key idx_ai_audit_time (create_time),
    key idx_ai_audit_denied (is_denied)
) engine=innodb comment = '智能助理审计日志';

-- =============================================================
-- 附：需要配置的字典（通过后台「系统管理-字典管理」录入，不在此脚本插入）
-- =============================================================
-- erp_item_category   物料类别
-- erp_supplier_level  供应商等级    A/B/C
-- erp_po_status       采购订单状态  0草稿 1已审核 2部分入库 3全部入库 4已关闭
-- erp_receipt_status  入库单状态    0草稿 1已过账
-- erp_warehouse_type  仓库类型      1国内仓 2海外仓 3在途仓
-- erp_currency        币种          CNY/USD/EUR/JPY/GBP
-- erp_biz_type        库存业务类型  PURCHASE_IN/SALE_OUT/ADJUST/TRANSFER

-- =============================================================
-- 附：数据自检 SQL（导数据后跑一遍）
-- =============================================================
-- ① 库存余额与流水是否一致（应返回 0 行）
-- select s.item_id, s.warehouse_id, s.qty, sum(l.change_qty) as log_sum
-- from inv_stock s
-- left join inv_stock_log l on l.item_id = s.item_id and l.warehouse_id = s.warehouse_id
-- group by s.item_id, s.warehouse_id, s.batch_no, s.qty
-- having s.qty <> ifnull(sum(l.change_qty), 0);

-- ② 订单明细是否超收（应返回 0 行）
-- select * from po_order_item where received_qty > qty;

-- ③ 订单状态与入库进度是否匹配（应返回 0 行）
-- select o.order_no, o.status, sum(i.qty) qty, sum(i.received_qty) recv
-- from po_order o join po_order_item i on i.order_id = o.id
-- group by o.id, o.order_no, o.status
-- having (o.status = '3' and sum(i.received_qty) < sum(i.qty))
--     or (o.status = '2' and (sum(i.received_qty) = 0 or sum(i.received_qty) >= sum(i.qty)));
