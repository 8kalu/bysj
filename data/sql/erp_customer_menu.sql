USE `ry-erp`;

-- 菜单 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111742535049072642, '客户主数据', 1900000000000000001, 1, 'customer', 'erp/customer/index', 'N', 'Y', 'C', '0', '0', 'erp:customer:list', '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '客户主数据菜单');

-- 按钮 SQL
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111742535049072643, '客户主数据查询', 2111742535049072642, 1,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:customer:query',        '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111742535049072644, '客户主数据新增', 2111742535049072642, 2,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:customer:add',          '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111742535049072645, '客户主数据修改', 2111742535049072642, 3,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:customer:edit',         '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');

insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111742535049072646, '客户主数据删除', 2111742535049072642, 4,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:customer:remove',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');
insert into sys_menu (menu_id, menu_name, parent_id, order_num, path, component, is_frame, is_cache, menu_type, visible, status, perms, icon, create_dept, create_by, create_time, update_by, update_time, remark)
values(2111742535049072647, '客户主数据导出', 2111742535049072642, 5,  '#', '', 'N', 'Y', 'F', '0', '0', 'erp:customer:export',       '#', 1761000000000000103, 1761100000000000001, sysdate(), null, null, '');
