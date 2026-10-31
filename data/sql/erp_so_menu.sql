-- 销售订单 / 出库单 页面菜单
USE `ry-erp`;

DELETE FROM sys_menu WHERE menu_id IN (1900000000000000070, 1900000000000000071);

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark)
VALUES
(1900000000000000070, '销售订单', 1900000000000000001, 2, 'so', 'erp/so/index', 'N', 'Y',
 'C', '0', '0', 'erp:so:list', 'shopping', 1761000000000000103, 1761100000000000001, sysdate(), '销售订单'),
(1900000000000000071, '出库单', 1900000000000000001, 3, 'shipment', 'erp/shipment/index', 'N', 'Y',
 'C', '0', '0', 'erp:shipment:list', 'upload', 1761000000000000103, 1761100000000000001, sysdate(), '销售出库单');

INSERT IGNORE INTO sys_role_menu (role_id, menu_id) VALUES
(1761300000000000003, 1900000000000000070),
(1761300000000000003, 1900000000000000071),
(1761300000000000004, 1900000000000000070),
(1761300000000000004, 1900000000000000071);

SELECT menu_id, menu_name, path, component, is_frame, is_cache, perms
FROM sys_menu WHERE menu_id IN (1900000000000000070, 1900000000000000071);
