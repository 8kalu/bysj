USE `ry-erp`;

SELECT menu_id, parent_id, menu_name, menu_type, path, component, perms, order_num
FROM sys_menu
WHERE menu_id = 1900000000000000001
   OR parent_id = 1900000000000000001
   OR parent_id IN (SELECT menu_id FROM (SELECT menu_id FROM sys_menu WHERE parent_id = 1900000000000000001) t)
ORDER BY parent_id, order_num, menu_id;
