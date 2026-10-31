USE `ry-erp`;

SELECT user_id, user_name, nick_name, dept_id, status FROM sys_user ORDER BY user_id;

SELECT dept_id, parent_id, dept_name, ancestors FROM sys_dept ORDER BY dept_id;

SELECT role_id, role_name, role_key, data_scope FROM sys_role;

SELECT user_id, role_id FROM sys_user_role ORDER BY user_id;
