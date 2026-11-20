-- M2-01 供应商对账单：菜单 + 权限点
-- 幂等：按 menu_id 先删后插。87/88/89 已核实为空闲（81~86 是导出/红冲，91/92 已清理）。
-- 刻意不授予 test1/test2 测试角色，保证 AC-9「无权限 403」可验。
USE `ry-erp`;

DELETE FROM sys_menu WHERE menu_id BETWEEN 1900000000000000087 AND 1900000000000000089;

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark) VALUES
(1900000000000000087, '供应商对账单', 1900000000000000001, 21, 'statement', 'erp/statement/index', 'N', 'Y',
 'C', '0', '0', 'erp:statement:list',   'documentation', 1761000000000000103, 1761100000000000001, sysdate(), 'M2-01 按自然月结算'),
(1900000000000000088, '对账单查询',   1900000000000000087, 1, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:statement:list',   '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000089, '对账单导出',   1900000000000000087, 2, '#', '', 'N', 'Y',
 'F', '0', '0', 'erp:statement:export', '#', 1761000000000000103, 1761100000000000001, sysdate(), '');

SELECT menu_id, menu_name, parent_id, menu_type, perms, path, component
FROM sys_menu
WHERE menu_id BETWEEN 1900000000000000087 AND 1900000000000000089
ORDER BY menu_id;
