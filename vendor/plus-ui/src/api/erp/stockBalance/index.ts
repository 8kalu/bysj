import type { StockBalanceQuery, StockBalanceVO } from '@/api/erp/stockBalance/types';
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
