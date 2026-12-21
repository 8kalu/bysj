import type { PoOrderForm, PoOrderItemVO, PoOrderQuery, PoOrderVO } from '@/api/erp/po/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/**
 * 查询采购订单列表
 */
export const listPo = (query?: PoOrderQuery): AxiosPromise<PageResult<PoOrderVO>> => {
  return request({
    url: '/erp/po/list',
    method: 'get',
    params: query
  });
};

/**
 * 查询订单明细
 */
export const listPoItems = (id: string | number): AxiosPromise<PoOrderItemVO[]> => {
  return request({
    url: '/erp/po/' + id + '/items',
    method: 'get'
  });
};

/**
 * 新建采购订单（草稿）
 */
export const addPo = (data: PoOrderForm) => {
  return request({
    url: '/erp/po',
    method: 'post',
    data: data
  });
};

/**
 * 审核采购订单
 */
export const auditPo = (id: string | number) => {
  return request({
    url: '/erp/po/audit/' + id,
    method: 'post'
  });
};

/**
 * 关闭采购订单
 */
export const closePo = (id: string | number) => {
  return request({
    url: '/erp/po/close/' + id,
    method: 'post'
  });
};
