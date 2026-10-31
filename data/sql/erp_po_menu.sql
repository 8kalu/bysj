-- 采购订单页面菜单（主子表，手写页面）
USE `ry-erp`;

-- 原来的按钮型 perm 菜单改为页面菜单，避免同一 perm 重复
DELETE FROM sys_menu WHERE menu_id = 1900000000000000011;
DELETE FROM sys_role_menu WHERE menu_id = 1900000000000000011;

DELETE FROM sys_menu WHERE menu_id = 1900000000000000030;

INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark)
VALUES (1900000000000000030, '采购订单', 1900000000000000001, 9, 'po', 'erp/po/index', 'N', 'Y',
        'C', '0', '0', 'erp:po:list', 'documentation', 1761000000000000103, 1761100000000000001, sysdate(), '采购订单管理');

-- 授予两个测试角色
INSERT IGNORE INTO sys_role_menu (role_id, menu_id) VALUES
(1761300000000000003, 1900000000000000030),
(1761300000000000004, 1900000000000000030);

SELECT menu_id, menu_name, menu_type, path, component, perms
FROM sys_menu
WHERE parent_id = 1900000000000000001
ORDER BY order_num, menu_id;
