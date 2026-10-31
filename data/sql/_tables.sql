USE `ry-vue`;

SELECT table_name, engine, table_comment
FROM information_schema.tables
WHERE table_schema = 'ry-vue'
  AND (table_name LIKE 'md\_%' OR table_name LIKE 'po\_%'
       OR table_name LIKE 'inv\_%' OR table_name = 'ai_audit_log')
ORDER BY table_name;
