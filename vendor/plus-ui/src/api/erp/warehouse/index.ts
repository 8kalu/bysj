import type { WarehouseForm, WarehouseQuery, WarehouseVO } from '@/api/erp/warehouse/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/**
 * 查询仓库主数据列表
 * @param query
 * @returns {*}
 */
export const listWarehouse = (query?: WarehouseQuery): AxiosPromise<PageResult<WarehouseVO>> => {
  return request({
    url: '/erp/warehouse/list',
    method: 'get',
    params: query
  });
};

/**
 * 查询仓库主数据详细
 * @param id
 */
export const getWarehouse = (id: string | number): AxiosPromise<WarehouseVO> => {
  return request({
    url: '/erp/warehouse/' + id,
    method: 'get'
  });
};

/**
 * 新增仓库主数据
 * @param data
 */
export const addWarehouse = (data: WarehouseForm) => {
  return request({
    url: '/erp/warehouse',
    method: 'post',
    data: data
  });
};

/**
 * 修改仓库主数据
 * @param data
 */
export const updateWarehouse = (data: WarehouseForm) => {
  return request({
    url: '/erp/warehouse',
    method: 'put',
    data: data
  });
};



/**
 * 删除仓库主数据
 * @param id
 */
export const delWarehouse = (id: string | number | Array<string | number>) => {
  return request({
    url: '/erp/warehouse/' + id,
    method: 'delete'
  });
};
