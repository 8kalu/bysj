USE `ry-vue`;

SELECT 'sys_user' AS tbl, COUNT(*) AS cnt FROM sys_user
UNION ALL SELECT 'sys_menu', COUNT(*) FROM sys_menu
UNION ALL SELECT 'sys_dept', COUNT(*) FROM sys_dept
UNION ALL SELECT 'sys_role', COUNT(*) FROM sys_role
UNION ALL SELECT 'wash_order', COUNT(*) FROM wash_order;

SELECT user_id, user_name, nick_name, status, del_flag
FROM sys_user
WHERE user_name IN ('admin', 'test');

SHOW TABLES LIKE 'md%';
SHOW TABLES LIKE 'po%';
SHOW TABLES LIKE 'inv%';
