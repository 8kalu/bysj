-- 销售模块权限（页面待 Sprint 1 第 8 步补，先挂按钮型菜单）
USE `ry-erp`;

DELETE FROM sys_menu WHERE menu_id BETWEEN 1900000000000000041 AND 1900000000000000050;
DELETE FROM sys_role_menu WHERE menu_id BETWEEN 1900000000000000041 AND 1900000000000000050;

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark) VALUES
(1900000000000000041, '销售订单查询', 1900000000000000001, 21, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:so:list',    '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000042, '销售订单详情', 1900000000000000001, 22, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:so:query',   '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000043, '销售订单新增', 1900000000000000001, 23, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:so:add',     '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000044, '销售订单审核', 1900000000000000001, 24, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:so:audit',   '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000045, '销售订单关闭', 1900000000000000001, 25, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:so:close',   '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000046, '出库单查询',   1900000000000000001, 26, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:shipment:list', '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000047, '出库单新增',   1900000000000000001, 27, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:shipment:add',  '#', 1761000000000000103, 1761100000000000001, sysdate(), ''),
(1900000000000000048, '出库过账',     1900000000000000001, 28, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:shipment:post', '#', 1761000000000000103, 1761100000000000001, sysdate(), '');

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT 1761300000000000003, menu_id FROM sys_menu WHERE menu_id BETWEEN 1900000000000000041 AND 1900000000000000048;

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT 1761300000000000004, menu_id FROM sys_menu WHERE menu_id BETWEEN 1900000000000000041 AND 1900000000000000048;

SELECT menu_id, menu_name, perms FROM sys_menu WHERE menu_id BETWEEN 1900000000000000041 AND 1900000000000000048 ORDER BY menu_id;
