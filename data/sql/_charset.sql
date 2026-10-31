USE `ry-vue`;

SELECT user_id, user_name, nick_name, email FROM sys_user ORDER BY user_id;
SELECT dept_id, dept_name FROM sys_dept ORDER BY dept_id LIMIT 5;
SELECT menu_id, menu_name FROM sys_menu ORDER BY menu_id LIMIT 5;
