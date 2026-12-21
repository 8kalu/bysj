-- M2-03 单据红冲权限收敛（幂等，可重复执行）
--
-- 背景（2026-11-10 实测）：
--   sys_menu 里 1900000000000000085 / 86 是 2026-10-31 手工插入的既有红冲权限点，
--   当时没有写进任何 SQL 脚本（数据库迁移无版本化，见 docs/基建体检-2026-10-31.md P0-2），
--   且已授权给 test1 / test2 两个测试角色 —— 导致 AC-8「无权限账号红冲返回 403」验不过。
-- 本脚本做三件事：
--   1) 清理 2026-11-10 误建的重复权限点 91 / 92
--   2) 用 INSERT IGNORE 把 85 / 86 固化进脚本，保证换机器也能复现
--   3) 按 spec §8「红冲高危，默认只给管理员和仓库主管」撤销两个测试角色的授权
--      （超管 role_id=1761300000000000001 走 *:* ，无需写 sys_role_menu）
USE `ry-erp`;

-- 后续调拨模块复用了 91 / 92，只清理仍属于红冲的旧权限。
DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.menu_id = rm.menu_id
WHERE m.menu_id IN (1900000000000000091, 1900000000000000092)
  AND m.perms IN ('erp:receipt:reverse', 'erp:shipment:reverse');

DELETE FROM sys_menu WHERE menu_id IN (1900000000000000091, 1900000000000000092)
  AND perms IN ('erp:receipt:reverse', 'erp:shipment:reverse');

INSERT IGNORE INTO sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache,
                             menu_type, visible, status, perms, icon, create_dept, create_by, create_time, remark) VALUES
(1900000000000000085, '入库单红冲', 1900000000000000001, 21, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:receipt:reverse',  '#', 1761000000000000103, 1761100000000000001, sysdate(), 'M2-03'),
(1900000000000000086, '出库单红冲', 1900000000000000001, 22, '#', '', 'N', 'Y', 'F', '0', '0', 'erp:shipment:reverse', '#', 1761000000000000103, 1761100000000000001, sysdate(), 'M2-03');

DELETE FROM sys_role_menu
WHERE menu_id IN (1900000000000000085, 1900000000000000086)
  AND role_id IN (1761300000000000003, 1761300000000000004);

-- 验证 1：应只剩 85 / 86 两条 F 类型红冲权限
SELECT menu_id, menu_name, menu_type, perms FROM sys_menu
WHERE perms IN ('erp:receipt:reverse', 'erp:shipment:reverse') ORDER BY menu_id;
-- 验证 2：应为 0 行（测试角色无红冲权限，AC-8 才可验）
SELECT role_id, menu_id FROM sys_role_menu
WHERE menu_id IN (1900000000000000085, 1900000000000000086);
