-- 本土化裁剪：删除运维/代码生成/演示/工作流/AI 控制台菜单，只保留「系统管理 + ERP 管理」
USE `ry-erp`;

DROP TEMPORARY TABLE IF EXISTS tmp_del_menu;
CREATE TEMPORARY TABLE tmp_del_menu (menu_id BIGINT PRIMARY KEY);

INSERT INTO tmp_del_menu (menu_id)
WITH RECURSIVE tree AS (
    SELECT menu_id FROM sys_menu WHERE menu_id IN (
        1761400000000000002,  -- 系统监控
        1761400000000000003,  -- 系统工具（代码生成）
        1761400000000000005,  -- 测试菜单（demo）
        1761400000000011616,  -- 工作流
        1761400000000011618,  -- 我的任务
        1761400000000000004,  -- PLUS 官网外链
        1761400000000000008   -- AI 会话
    )
    UNION ALL
    SELECT m.menu_id FROM sys_menu m JOIN tree t ON m.parent_id = t.menu_id
)
SELECT menu_id FROM tree;

SELECT COUNT(*) AS 待删菜单数 FROM tmp_del_menu;

DELETE FROM sys_role_menu WHERE menu_id IN (SELECT menu_id FROM tmp_del_menu);
DELETE FROM sys_menu WHERE menu_id IN (SELECT menu_id FROM tmp_del_menu);

DROP TEMPORARY TABLE tmp_del_menu;

SELECT menu_id, parent_id, menu_name, path, menu_type
FROM sys_menu
WHERE parent_id = 0
ORDER BY order_num, menu_id;
