-- M2-05 库存调拨：菜单 + 6 个权限点
-- 幂等：按 menu_id 先删后插。90~96 已实测为空闲（81~89 被导出/红冲/对账单占用）。
-- 刻意不授予 test1/test2 测试角色，保证 AC-8「无权限 403」可验。
-- 注意：一级目录 path 不带 /，is_frame='N'、is_cache='Y'，否则会白屏（PROGRESS §5）。
USE `ry-erp`;

DELETE FROM sys_menu WHERE menu_id BETWEEN 1900000000000000090 AND 1900000000000000096;

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark) VALUES
(1900000000000000090, '库存调拨', 1900000000000000001, 22, 'transfer', 'erp/transfer/index', 'N', 'Y',
 'C', '0', '0', 'erp:transfer:list',     'transfer', 1761000000000000103, 1761100000000000001, sysdate(), 'M2-05 两仓一进一出'),
(1900000000000000091, '调拨查询', 1900000000000000090, 1, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:transfer:list',     '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000092, '调拨新增', 1900000000000000090, 2, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:transfer:add',      '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000093, '调拨过账', 1900000000000000090, 3, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:transfer:post',     '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000094, '调拨红冲', 1900000000000000090, 4, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:transfer:reverse',  '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000095, '调拨导出', 1900000000000000090, 5, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:transfer:export',   '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000096, '调拨明细', 1900000000000000090, 6, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:transfer:query',    '#', 1761000000000000103, 1761100000000000001, sysdate(), '');

SELECT menu_id, menu_name, parent_id, menu_type, perms, path, component
FROM sys_menu
WHERE menu_id BETWEEN 1900000000000000090 AND 1900000000000000096
ORDER BY menu_id;
