import type { CustomerForm, CustomerQuery, CustomerVO } from '@/api/erp/customer/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/**
 * 查询客户主数据列表
 * @param query
 * @returns {*}
 */
export const listCustomer = (query?: CustomerQuery): AxiosPromise<PageResult<CustomerVO>> => {
  return request({
    url: '/erp/customer/list',
    method: 'get',
    params: query
  });
};

/**
 * 查询客户主数据详细
 * @param id
 */
export const getCustomer = (id: string | number): AxiosPromise<CustomerVO> => {
  return request({
    url: '/erp/customer/' + id,
    method: 'get'
  });
};

/**
 * 新增客户主数据
 * @param data
 */
export const addCustomer = (data: CustomerForm) => {
  return request({
    url: '/erp/customer',
    method: 'post',
    data: data
  });
};

/**
 * 修改客户主数据
 * @param data
 */
export const updateCustomer = (data: CustomerForm) => {
  return request({
    url: '/erp/customer',
    method: 'put',
    data: data
  });
};



/**
 * 删除客户主数据
 * @param id
 */
export const delCustomer = (id: string | number | Array<string | number>) => {
  return request({
    url: '/erp/customer/' + id,
    method: 'delete'
  });
};
