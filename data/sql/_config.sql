USE `ry-vue`;

SELECT config_id, config_name, config_key, config_value
FROM sys_config
ORDER BY config_id;
