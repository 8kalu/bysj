-- =============================================================
-- 知识库表（RAG 检索单元）
-- 设计原则：
--   1. kb_doc   = 一篇文档
--   2. kb_chunk = 按条款切分后的检索单元，带 clause_no / anchor 以便溯源跳转
--   3. 全文索引用 MySQL 8 的 ngram 解析器，中文按 2-gram 切，无需额外分词服务
-- 执行：mysql -uroot --default-character-set=utf8mb4 ry-erp -e "source kb_schema.sql"
-- =============================================================

USE `ry-erp`;

-- -------------------------------------------------------------
-- 1. 文档主表
-- -------------------------------------------------------------
create table if not exists kb_doc (
    id              bigint(20)    not null                comment '主键',
    doc_code        varchar(64)   not null                comment '文档编号',
    title           varchar(200)  not null                comment '文档标题',
    doc_type        varchar(32)   default null            comment '类型（制度/合同/手册）',
    supplier_id     bigint(20)    default null            comment '关联供应商（合同用）',
    effective_date  date          default null            comment '生效日期',
    expire_date     date          default null            comment '失效日期',
    source_file     varchar(500)  default null            comment '原始文件路径',
    page_count      int           default 0               comment '页数',
    status          char(1)       default '0'             comment '状态（0正常 1停用）',
    del_flag        char(1)       default '0'             comment '删除标志',
    create_dept     bigint(20)    default null            comment '创建部门',
    create_by       bigint(20)    default null            comment '创建者',
    create_time     datetime      default null            comment '创建时间',
    update_by       bigint(20)    default null            comment '更新者',
    update_time     datetime      default null            comment '更新时间',
    remark          varchar(500)  default null            comment '备注',
    primary key (id),
    unique key uk_kb_doc_code (doc_code),
    key idx_kb_doc_type (doc_type)
) engine=innodb comment = '知识库文档';

-- -------------------------------------------------------------
-- 2. 条款块（检索单元）
-- -------------------------------------------------------------
create table if not exists kb_chunk (
    id              bigint(20)    not null                comment '主键',
    doc_id          bigint(20)    not null                comment '所属文档',
    clause_no       varchar(64)   default null            comment '条款号（第十二条）',
    clause_path     varchar(200)  default null            comment '层级路径（第三章 > 第十二条）',
    page_no         int           default null            comment '页码',
    anchor          varchar(64)   default null            comment '前端跳转锚点',
    title           varchar(200)  default null            comment '条款小标题',
    content         text                                  comment '条款正文',
    char_len        int           default 0               comment '字数',
    create_time     datetime      default null            comment '创建时间',
    primary key (id),
    key idx_kb_chunk_doc (doc_id),
    fulltext key ft_kb_chunk (title, content) with parser ngram
) engine=innodb comment = '知识库条款块';
