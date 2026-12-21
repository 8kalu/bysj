-- 对话审计为重试提供稳定的事件号，历史会话按提交人和会话查询。
SET @ddl = IF(EXISTS (SELECT 1 FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'ai_audit_log' AND column_name = 'event_key'),
    'DO 0',
    'ALTER TABLE ai_audit_log ADD COLUMN event_key CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NULL,
     ADD UNIQUE KEY uk_ai_audit_event (event_key),
     ADD KEY idx_ai_audit_history (user_id, session_id, create_time, id)');
PREPARE migrate_trace FROM @ddl;
EXECUTE migrate_trace;
DEALLOCATE PREPARE migrate_trace;

-- 一次确认在采购单事务内保存会话、提交人和确认时间。
SET @ddl = IF(EXISTS (SELECT 1 FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'erp_po_create_request' AND column_name = 'assistant_session_id'),
    'DO 0',
    'ALTER TABLE erp_po_create_request ADD COLUMN assistant_session_id VARCHAR(64) NULL,
     ADD COLUMN confirmed_at DATETIME(3) NULL,
     ADD KEY idx_po_request_session (assistant_session_id, user_id, confirmed_at)');
PREPARE migrate_trace FROM @ddl;
EXECUTE migrate_trace;
DEALLOCATE PREPARE migrate_trace;
