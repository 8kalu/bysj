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

-- =============================================================
-- 3. 示例语料（3 篇文档 / 16 个条款块），用于打通检索链路
-- =============================================================
delete from kb_chunk where doc_id between 7000001 and 7000009;
delete from kb_doc   where id     between 7000001 and 7000009;

insert into kb_doc (id, doc_code, title, doc_type, effective_date, page_count, status, del_flag, create_time, create_by) values
(7000001, 'POL-PUR-001', '采购管理制度', '制度', '2026-01-01', 12, '0', '0', sysdate(), 1),
(7000002, 'POL-SUP-002', '供应商管理办法', '制度', '2026-01-01', 8, '0', '0', sysdate(), 1),
(7000003, 'CTR-SUP-2026-018', '年度采购框架合同（模板）', '合同', '2026-03-01', 6, '0', '0', sysdate(), 1);

insert into kb_chunk (id, doc_id, clause_no, clause_path, page_no, anchor, title, content, char_len, create_time) values
-- 采购管理制度
(7100001, 7000001, '第一章 第一条', '第一章 总则 > 第一条', 1, 'c1', '目的与适用范围',
 '为规范公司采购行为，明确采购流程与审批权限，控制采购成本与供应风险，特制定本制度。本制度适用于公司及各分子公司的全部物资采购、服务采购与工程采购活动，包括跨境采购业务。', 96, sysdate()),
(7100002, 7000001, '第二章 第五条', '第二章 采购流程 > 第五条', 2, 'c5', '请购与审批',
 '采购需求由使用部门提出请购申请，经部门负责人审核后提交采购部。单笔采购金额超过五万元的，须经分管副总经理审批；超过二十万元的，须经总经理审批并报董事会备案。', 84, sysdate()),
(7100003, 7000001, '第二章 第七条', '第二章 采购流程 > 第七条', 3, 'c7', '供应商选择',
 '采购部应从合格供应商名录中选择供应商，原则上应取得不少于三家供应商的报价并进行比价。独家供货或紧急采购无法比价的，须在请购单中说明原因并留存审批记录。', 82, sysdate()),
(7100004, 7000001, '第三章 第十二条', '第三章 交期管理 > 第十二条', 5, 'c12', '逾期交货的处理',
 '供应商应在合同约定的交货期内完成交付。逾期交货的，采购部应书面催告；逾期超过七日的，按合同总金额的千分之三每日计收违约金；逾期超过三十日的，公司有权解除合同并要求赔偿因此造成的全部损失。', 96, sysdate()),
(7100005, 7000001, '第三章 第十三条', '第三章 交期管理 > 第十三条', 6, 'c13', '到货验收与入库',
 '物资到货后由仓库管理员依据采购订单核对品名、规格、数量与交期，验收合格后办理入库手续并登记库存台账。数量短缺或质量不符的，应在收货当日填写差异单并通知采购部处理。', 84, sysdate()),
(7100006, 7000001, '第四章 第十六条', '第四章 库存管理 > 第十六条', 8, 'c16', '安全库存与补货',
 '各类物资应设定安全库存，当可用库存低于安全库存时，采购部应启动补货流程。补货数量应结合在途数量、平均月消耗量与供应商交期综合测算，避免过量采购造成资金占用。', 82, sysdate()),
(7100007, 7000001, '第五章 第二十一条', '第五章 责任与监督 > 第二十一条', 11, 'c21', '违规处理',
 '采购人员不得收受供应商回扣、礼品或其他不当利益。违反规定的，视情节给予警告、降职直至解除劳动合同；构成犯罪的，移送司法机关处理。', 70, sysdate()),

-- 供应商管理办法
(7100008, 7000002, '第二章 第四条', '第二章 准入 > 第四条', 2, 's4', '供应商准入条件',
 '申请准入的供应商须提供营业执照、资质证书、近三年财务报表及主要客户清单。采购部会同质量部进行现场考察，考察合格后列入合格供应商名录，准入有效期为两年。', 76, sysdate()),
(7100009, 7000002, '第三章 第八条', '第三章 评价 > 第八条', 4, 's8', '供应商分级',
 '供应商按年度评价结果分为 A、B、C 三级。A 级供应商为战略合作伙伴，可享受优先付款与联合开发；B 级为合格供应商，正常合作；C 级为观察供应商，限期整改，连续两年 C 级的取消准入资格。', 90, sysdate()),
(7100010, 7000002, '第三章 第九条', '第三章 评价 > 第九条', 5, 's9', '准时交付率考核',
 '准时交付率指在约定交货期内完成入库的订单行数占该供应商同期订单行总数的比例，是供应商年度评价的核心指标之一。准时交付率低于百分之九十的，不得评为 A 级。', 84, sysdate()),
(7100011, 7000002, '第四章 第十二条', '第四章 淘汰 > 第十二条', 7, 's12', '淘汰机制',
 '供应商出现下列情形之一的，予以淘汰并移出名录：一、连续三年评价为 C 级；二、发生重大质量事故；三、提供虚假资质材料；四、存在商业贿赂行为。', 76, sysdate()),

-- 框架合同
(7100012, 7000003, '第 3 条', '第二条 交付 > 第 3 条', 2, 'ck3', '交付与延期',
 '乙方应按照采购订单载明的交货期交付货物。因乙方原因导致迟延交付的，每迟延一日按迟延部分货款的千分之三向甲方支付违约金，累计不超过合同总金额的百分之二十。', 84, sysdate()),
(7100013, 7000003, '第 5 条', '第三条 质量 > 第 5 条', 3, 'ck5', '质量异议期',
 '甲方应在收货后十五日内完成验收并提出质量异议。逾期未提出异议的，视为货物质量符合约定，但隐蔽瑕疵不受此限。', 62, sysdate()),
(7100014, 7000003, '第 8 条', '第四条 价款与结算 > 第 8 条', 4, 'ck8', '付款条件',
 '甲方在收到乙方开具的合规发票且货物验收合格后三十日内支付货款。乙方逾期交付或交付不合格的，甲方有权相应顺延付款且不承担逾期付款责任。', 76, sysdate()),
(7100015, 7000003, '第 11 条', '第五条 违约与解除 > 第 11 条', 5, 'ck11', '解除权',
 '乙方迟延交付超过三十日，或同一合同年度内累计迟延交付达三次的，甲方有权书面通知解除本合同，并要求乙方赔偿由此造成的直接损失。', 72, sysdate()),
(7100016, 7000003, '第 14 条', '第六条 争议解决 > 第 14 条', 6, 'ck14', '争议解决',
 '因本合同引起的争议，双方应友好协商解决；协商不成的，提交甲方所在地有管辖权的人民法院诉讼解决。本合同适用中华人民共和国法律。', 68, sysdate());

-- =============================================================
-- 4. 验证：中文全文检索
-- =============================================================
select c.id, d.title, c.clause_no, c.title as clause_title,
       round(match(c.title, c.content) against ('延迟交货' in natural language mode), 4) as score
from kb_chunk c join kb_doc d on d.id = c.doc_id
where match(c.title, c.content) against ('延迟交货' in natural language mode)
order by score desc
limit 5;
