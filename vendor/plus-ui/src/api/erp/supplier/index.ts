import type { SupplierForm, SupplierQuery, SupplierVO } from '@/api/erp/supplier/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/**
 * 查询供应商主数据列表
 * @param query
 * @returns {*}
 */
export const listSupplier = (query?: SupplierQuery): AxiosPromise<PageResult<SupplierVO>> => {
  return request({
    url: '/erp/supplier/list',
    method: 'get',
    params: query
  });
};

/**
 * 查询供应商主数据详细
 * @param id
 */
export const getSupplier = (id: string | number): AxiosPromise<SupplierVO> => {
  return request({
    url: '/erp/supplier/' + id,
    method: 'get'
  });
};

/**
 * 新增供应商主数据
 * @param data
 */
export const addSupplier = (data: SupplierForm) => {
  return request({
    url: '/erp/supplier',
    method: 'post',
    data: data
  });
};

/**
 * 修改供应商主数据
 * @param data
 */
export const updateSupplier = (data: SupplierForm) => {
  return request({
    url: '/erp/supplier',
    method: 'put',
    data: data
  });
};



/**
 * 删除供应商主数据
 * @param id
 */
export const delSupplier = (id: string | number | Array<string | number>) => {
  return request({
    url: '/erp/supplier/' + id,
    method: 'delete'
  });
};
