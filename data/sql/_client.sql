USE `ry-vue`;

SELECT client_id, client_key, client_secret, grant_type, status
FROM sys_client;

SELECT role_id, role_name, role_key FROM sys_role;

SELECT user_id, user_name FROM sys_user WHERE user_id = 1;
