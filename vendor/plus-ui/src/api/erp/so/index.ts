import type { SoOrderForm, SoOrderItemVO, SoOrderQuery, SoOrderVO } from '@/api/erp/so/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/** 查询销售订单列表 */
export const listSo = (query?: SoOrderQuery): AxiosPromise<PageResult<SoOrderVO>> => {
  return request({ url: '/erp/so/list', method: 'get', params: query });
};

/** 查询订单明细 */
export const listSoItems = (id: string | number): AxiosPromise<SoOrderItemVO[]> => {
  return request({ url: '/erp/so/' + id + '/items', method: 'get' });
};

/** 新建销售订单（草稿） */
export const addSo = (data: SoOrderForm) => {
  return request({ url: '/erp/so', method: 'post', data });
};

/** 审核（占用库存） */
export const auditSo = (id: string | number) => {
  return request({ url: '/erp/so/audit/' + id, method: 'post' });
};

/** 关闭 */
export const closeSo = (id: string | number) => {
  return request({ url: '/erp/so/close/' + id, method: 'post' });
};
