USE `ry-erp`;

DELETE FROM sys_menu WHERE menu_id = 1900000000000000001;

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark)
VALUES (1900000000000000001, 'ERP 管理', 0, 5, 'erp', NULL, 'N', 'Y',
        'M', '0', '0', '', 'shopping', 1761000000000000103, 1761100000000000001, sysdate(), 'ERP 业务模块');

SELECT menu_id, menu_name, parent_id, menu_type FROM sys_menu WHERE menu_id = 1900000000000000001;
