-- 库存余额由库存事务维护，撤销早期生成的写权限，保留查询和导出。
START TRANSACTION;
DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.menu_id = rm.menu_id
WHERE m.perms IN ('erp:stockBalance:add', 'erp:stockBalance:edit', 'erp:stockBalance:remove');

DELETE FROM sys_menu
WHERE menu_type = 'F'
  AND perms IN ('erp:stockBalance:add', 'erp:stockBalance:edit', 'erp:stockBalance:remove');
COMMIT;
