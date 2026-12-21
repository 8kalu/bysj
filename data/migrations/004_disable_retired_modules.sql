-- 下线已移除的模块入口。保留菜单记录与角色关联，便于回退。
START TRANSACTION;
UPDATE sys_menu SET status = '1'
WHERE (menu_type = 'C' AND (
           component LIKE 'tool/gen/%' OR component LIKE 'demo/%'
           OR component LIKE 'workflow/%' OR component LIKE 'ai/chat/%'
       ))
   OR (menu_type = 'F' AND (
           perms LIKE 'tool:gen:%' OR perms LIKE 'demo:%'
           OR perms LIKE 'workflow:%'
       ));

-- 目录还有启用的自定义子菜单时继续显示。
UPDATE sys_menu parent
LEFT JOIN sys_menu child ON child.parent_id = parent.menu_id AND child.status = '0'
SET parent.status = '1'
WHERE parent.menu_type = 'M' AND child.menu_id IS NULL
  AND parent.menu_id = 1761400000011630 AND parent.path = 'processMonitor';

UPDATE sys_menu parent
LEFT JOIN sys_menu child ON child.parent_id = parent.menu_id AND child.status = '0'
SET parent.status = '1'
WHERE parent.menu_type = 'M' AND parent.parent_id = 0 AND child.menu_id IS NULL
  AND (parent.menu_id, parent.path) IN (
      (1761400000000000003, 'tool'), (1761400000000000005, 'demo'),
      (1761400000011616, 'workflow'), (1761400000011618, 'task')
  );
COMMIT;
