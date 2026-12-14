-- 修复：ai_audit_log 的 intent / tool_name 过短
-- 症状：多工具查询时审计写入报 DataError(1406)，SSE 在发完引用块后中断，前端收不到 done
USE `ry-erp`;
ALTER TABLE ai_audit_log MODIFY COLUMN intent varchar(255) NULL COMMENT '意图（工具名拼接）';
ALTER TABLE ai_audit_log MODIFY COLUMN tool_name varchar(255) NULL COMMENT '工具名（多个拼接）';
SELECT column_name, column_type FROM information_schema.columns
WHERE table_schema='ry-erp' AND table_name='ai_audit_log' AND column_name IN ('intent','tool_name');