import type { StockBalanceForm, StockBalanceQuery, StockBalanceVO } from '@/api/erp/stockBalance/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/**
 * 查询库存余额列表
 * @param query
 * @returns {*}
 */
export const listStockBalance = (query?: StockBalanceQuery): AxiosPromise<PageResult<StockBalanceVO>> => {
  return request({
    url: '/erp/stockBalance/list',
    method: 'get',
    params: query
  });
};

/**
 * 查询库存余额详细
 * @param id
 */
export const getStockBalance = (id: string | number): AxiosPromise<StockBalanceVO> => {
  return request({
    url: '/erp/stockBalance/' + id,
    method: 'get'
  });
};

/**
 * 新增库存余额
 * @param data
 */
export const addStockBalance = (data: StockBalanceForm) => {
  return request({
    url: '/erp/stockBalance',
    method: 'post',
    data: data
  });
};

/**
 * 修改库存余额
 * @param data
 */
export const updateStockBalance = (data: StockBalanceForm) => {
  return request({
    url: '/erp/stockBalance',
    method: 'put',
    data: data
  });
};



/**
 * 删除库存余额
 * @param id
 */
export const delStockBalance = (id: string | number | Array<string | number>) => {
  return request({
    url: '/erp/stockBalance/' + id,
    method: 'delete'
  });
};
