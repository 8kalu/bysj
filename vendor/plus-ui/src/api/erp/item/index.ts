import type { ItemForm, ItemQuery, ItemVO } from '@/api/erp/item/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/**
 * 查询物料主数据列表
 * @param query
 * @returns {*}
 */
export const listItem = (query?: ItemQuery): AxiosPromise<PageResult<ItemVO>> => {
  return request({
    url: '/erp/item/list',
    method: 'get',
    params: query
  });
};

/**
 * 查询物料主数据详细
 * @param id
 */
export const getItem = (id: string | number): AxiosPromise<ItemVO> => {
  return request({
    url: '/erp/item/' + id,
    method: 'get'
  });
};

/**
 * 新增物料主数据
 * @param data
 */
export const addItem = (data: ItemForm) => {
  return request({
    url: '/erp/item',
    method: 'post',
    data: data
  });
};

/**
 * 修改物料主数据
 * @param data
 */
export const updateItem = (data: ItemForm) => {
  return request({
    url: '/erp/item',
    method: 'put',
    data: data
  });
};



/**
 * 删除物料主数据
 * @param id
 */
export const delItem = (id: string | number | Array<string | number>) => {
  return request({
    url: '/erp/item/' + id,
    method: 'delete'
  });
};
