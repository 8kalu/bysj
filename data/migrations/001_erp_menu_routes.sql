-- 修复 ERP 根目录的标记，保留已有菜单 ID 和角色关联。
START TRANSACTION;

UPDATE sys_menu SET is_frame = 'N', is_cache = 'Y'
WHERE menu_id = 1900000000000000001 AND parent_id = 0 AND menu_type = 'M' AND path = 'erp';

UPDATE sys_menu legacy
LEFT JOIN sys_menu page ON page.parent_id = legacy.parent_id
    AND page.menu_type = 'C' AND page.component = 'erp/receipt/index'
SET legacy.menu_name = '入库单', legacy.path = 'receipt', legacy.component = 'erp/receipt/index',
    legacy.menu_type = 'C', legacy.icon = 'inbox'
WHERE legacy.menu_id = 1900000000000000016 AND legacy.parent_id = 1900000000000000001
  AND legacy.menu_type = 'F' AND legacy.perms = 'erp:receipt:list' AND page.menu_id IS NULL;

UPDATE sys_menu legacy
LEFT JOIN sys_menu page ON page.parent_id = legacy.parent_id
    AND page.menu_type = 'C' AND page.component = 'erp/stockLog/index'
SET legacy.path = 'stockLog', legacy.component = 'erp/stockLog/index', legacy.menu_type = 'C', legacy.icon = 'list'
WHERE legacy.menu_id = 1900000000000000021 AND legacy.parent_id = 1900000000000000001
  AND legacy.menu_type = 'F' AND legacy.perms = 'erp:stock:log' AND page.menu_id IS NULL;

-- 已有自定义预警页面时保留原来的挂载。
INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time)
SELECT 1900000000000000100, '库存预警', root.menu_id, 8, 'stockAlert', 'erp/stockAlert/index', 'N', 'Y',
       'C', '0', '0', 'erp:stock:list', 'warning', root.create_dept, root.create_by, NOW()
FROM sys_menu root
WHERE root.menu_id = 1900000000000000001 AND root.path = 'erp'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE component = 'erp/stockAlert/index' AND menu_type = 'C');

SET @added_stock_alert = ROW_COUNT();

INSERT INTO sys_role_menu (role_id, menu_id)
SELECT DISTINCT rm.role_id, 1900000000000000100
FROM sys_role_menu rm JOIN sys_menu m ON m.menu_id = rm.menu_id
WHERE @added_stock_alert = 1 AND m.status = '0' AND m.perms = 'erp:stock:list'
  AND NOT EXISTS (
      SELECT 1 FROM sys_role_menu existing
      WHERE existing.role_id = rm.role_id AND existing.menu_id = 1900000000000000100
  );

-- 增补角色可选的按钮权限。导出权限由管理员按职责分配。
INSERT INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                      menu_type, visible, status, perms, icon, create_dept, create_by, create_time)
SELECT btn.id, btn.label, page.menu_id, btn.sort_order, '#', '', 'N', 'Y', 'F', '0', '0',
       btn.perm, '#', page.create_dept, page.create_by, NOW()
FROM (
    SELECT 1900000000000000101 AS id, '采购订单导出' AS label, 5 AS sort_order,
           'erp/po/index' AS component, 'erp:po:export' AS perm
    UNION ALL SELECT 1900000000000000102, '入库单导出', 5, 'erp/receipt/index', 'erp:receipt:export'
    UNION ALL SELECT 1900000000000000103, '销售订单导出', 5, 'erp/so/index', 'erp:so:export'
    UNION ALL SELECT 1900000000000000104, '出库单导出', 5, 'erp/shipment/index', 'erp:shipment:export'
    UNION ALL SELECT 1900000000000000105, '出库单详情', 1, 'erp/shipment/index', 'erp:shipment:query'
) btn
JOIN sys_menu page ON page.menu_id = (
    SELECT MIN(m.menu_id) FROM sys_menu m WHERE m.parent_id = 1900000000000000001
        AND m.menu_type = 'C' AND m.component = btn.component
)
WHERE NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.perms = btn.perm);

COMMIT;
