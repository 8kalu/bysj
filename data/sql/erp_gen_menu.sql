USE `ry-erp`;

-- itemMenu.sql
-- 菜单 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357441, '物料主数据', 1900000000000000001, 1, 'item', 'erp/item/index', 'N', 'Y', 'C', '0', '0', 'erp:item:list', '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '物料主数据菜单');

-- 按钮 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357442, '物料主数据查询', 2111723396599357441, 1,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:item:query',        '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357443, '物料主数据新增', 2111723396599357441, 2,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:item:add',          '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357444, '物料主数据修改', 2111723396599357441, 3,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:item:edit',         '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357445, '物料主数据删除', 2111723396599357441, 4,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:item:remove',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357446, '物料主数据导出', 2111723396599357441, 5,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:item:export',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');


-- stockBalanceMenu.sql
-- 菜单 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396536442881, '库存余额', 1900000000000000001, 1, 'stockBalance', 'erp/stockBalance/index', 'N', 'Y', 'C', '0', '0', 'erp:stockBalance:list', '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '库存余额菜单');

-- 按钮 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396536442882, '库存余额查询', 2111723396536442881, 1,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:stockBalance:query',        '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396536442883, '库存余额新增', 2111723396536442881, 2,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:stockBalance:add',          '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396536442884, '库存余额修改', 2111723396536442881, 3,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:stockBalance:edit',         '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396536442885, '库存余额删除', 2111723396536442881, 4,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:stockBalance:remove',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396536442886, '库存余额导出', 2111723396536442881, 5,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:stockBalance:export',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');


-- supplierMenu.sql
-- 菜单 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357447, '供应商主数据', 1900000000000000001, 1, 'supplier', 'erp/supplier/index', 'N', 'Y', 'C', '0', '0', 'erp:supplier:list', '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '供应商主数据菜单');

-- 按钮 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357448, '供应商主数据查询', 2111723396599357447, 1,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:supplier:query',        '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357449, '供应商主数据新增', 2111723396599357447, 2,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:supplier:add',          '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357450, '供应商主数据修改', 2111723396599357447, 3,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:supplier:edit',         '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357451, '供应商主数据删除', 2111723396599357447, 4,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:supplier:remove',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396599357452, '供应商主数据导出', 2111723396599357447, 5,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:supplier:export',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');


-- warehouseMenu.sql
-- 菜单 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396666466306, '仓库主数据', 1900000000000000001, 1, 'warehouse', 'erp/warehouse/index', 'N', 'Y', 'C', '0', '0', 'erp:warehouse:list', '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '仓库主数据菜单');

-- 按钮 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396666466307, '仓库主数据查询', 2111723396666466306, 1,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:warehouse:query',        '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396666466308, '仓库主数据新增', 2111723396666466306, 2,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:warehouse:add',          '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396666466309, '仓库主数据修改', 2111723396666466306, 3,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:warehouse:edit',         '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396666466310, '仓库主数据删除', 2111723396666466306, 4,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:warehouse:remove',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111723396666466311, '仓库主数据导出', 2111723396666466306, 5,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:warehouse:export',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

