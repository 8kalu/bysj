-- 智能工作台页面菜单
USE `ry-erp`;

DELETE FROM sys_menu WHERE menu_id = 1900000000000000060;

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark)
VALUES (1900000000000000060, '智能工作台', 1900000000000000001, 0, 'workbench', 'erp/workbench/index', 'N', 'Y',
        'C', '0', '0', '', 'message', 1761000000000000103, 1761100000000000001, sysdate(), '业务员智能工作台');

INSERT IGNORE INTO sys_role_menu (role_id, menu_id) VALUES
(1761300000000000003, 1900000000000000060),
(1761300000000000004, 1900000000000000060);

SELECT menu_id, menu_name, path, component, order_num FROM sys_menu WHERE menu_id = 1900000000000000060;
