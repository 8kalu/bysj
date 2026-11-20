-- M2-05 库存调拨：两张业务表（幂等，可重复执行）
-- 依据：docs/sdd/specs/M2-05-库存调拨/spec.md §6
-- 执行：mysql -uroot --default-character-set=utf8mb4 ry-erp -e "source erp_transfer_schema.sql"
-- 说明：调拨不改变资产总额，主表不含金额/币种/汇率；明细只有物料 + 数量。
USE `ry-erp`;

create table if not exists inv_transfer (
    id                 bigint(20)    not null                comment '主键',
    transfer_no        varchar(64)   not null                comment '调拨单号 TR+yyyyMMdd+8位',
    from_warehouse_id  bigint(20)    not null                comment '源仓库ID',
    to_warehouse_id    bigint(20)    not null                comment '目标仓库ID',
    transfer_date      date          not null                comment '调拨日期',
    status             char(1)       not null default '0'     comment '状态：0草稿 1已过账 2已红冲',
    operator_id        bigint(20)    default null            comment '经办人',
    post_time          datetime      default null            comment '过账时间',
    reverse_time       datetime      default null            comment '红冲时间',
    reverse_by         bigint(20)    default null            comment '红冲人',
    reverse_reason     varchar(255)  default null            comment '红冲说明',
    reverse_type       varchar(20)   default null            comment '红冲类型 MISTAKE/RETURN',
    remark             varchar(255)  default null            comment '备注',
    del_flag           char(1)       default '0'             comment '删除标志 0存在 1删除',
    create_dept        bigint(20)    default null            comment '创建部门',
    create_by          bigint(20)    default null            comment '创建者',
    create_time        datetime      default null            comment '创建时间',
    update_by          bigint(20)    default null            comment '更新者',
    update_time        datetime      default null            comment '更新时间',
    primary key (id),
    unique key uk_transfer_no (transfer_no),
    key idx_transfer_status (status),
    key idx_transfer_date (transfer_date)
) engine=innodb default charset=utf8mb4 comment = '库存调拨单';

create table if not exists inv_transfer_item (
    id            bigint(20)    not null                comment '主键',
    transfer_id   bigint(20)    not null                comment '调拨单ID',
    item_id       bigint(20)    not null                comment '物料ID',
    qty           decimal(18,4) not null                comment '调拨数量（同物料建单时合并）',
    remark        varchar(255)  default null            comment '行备注',
    create_dept   bigint(20)    default null            comment '创建部门',
    create_by     bigint(20)    default null            comment '创建者',
    create_time   datetime      default null            comment '创建时间',
    update_by     bigint(20)    default null            comment '更新者',
    update_time   datetime      default null            comment '更新时间',
    primary key (id),
    key idx_transfer_item_transfer (transfer_id),
    key idx_transfer_item_item (item_id)
) engine=innodb default charset=utf8mb4 comment = '库存调拨单明细';

-- 兼容首版建过的明细表（无 BaseEntity 五列）：幂等补列，不清数据
SET @c := (SELECT COUNT(*) FROM information_schema.columns
           WHERE table_schema = DATABASE() AND table_name = 'inv_transfer_item' AND column_name = 'create_dept');
SET @s := IF(@c = 0,
    'ALTER TABLE inv_transfer_item ADD COLUMN create_dept BIGINT(20) NULL COMMENT ''创建部门'', ADD COLUMN create_by BIGINT(20) NULL COMMENT ''创建者'', ADD COLUMN create_time DATETIME NULL COMMENT ''创建时间'', ADD COLUMN update_by BIGINT(20) NULL COMMENT ''更新者'', ADD COLUMN update_time DATETIME NULL COMMENT ''更新时间''',
    'DO 0');
PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
