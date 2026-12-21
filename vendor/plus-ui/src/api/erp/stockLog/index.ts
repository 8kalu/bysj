import type { StockLogQuery, StockLogVO } from '@/api/erp/stockLog/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/** 库存流水分页查询 */
export const listStockLog = (query?: StockLogQuery): AxiosPromise<PageResult<StockLogVO>> => {
  return request({ url: '/erp/stock/log/list', method: 'get', params: query });
};
