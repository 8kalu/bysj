import type { PoReceiptForm, PoReceiptItemVO, PoReceiptQuery, PoReceiptVO } from '@/api/erp/receipt/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/** 查询入库单列表 */
export const listReceipt = (query?: PoReceiptQuery): AxiosPromise<PageResult<PoReceiptVO>> => {
  return request({ url: '/erp/receipt/list', method: 'get', params: query });
};

/** 查询入库单明细 */
export const listReceiptItems = (id: string | number): AxiosPromise<PoReceiptItemVO[]> => {
  return request({ url: '/erp/receipt/' + id + '/items', method: 'get' });
};

/** 新建入库单（草稿） */
export const addReceipt = (data: PoReceiptForm) => {
  return request({ url: '/erp/receipt', method: 'post', data });
};

/** 无单入库（M2-04：不关联采购订单，草稿，不动库存） */
export const addUnorderedReceipt = (data: any) => {
  return request({ url: '/erp/receipt/unordered', method: 'post', data });
};

/** 入库过账 */
export const postReceipt = (id: string | number) => {
  return request({ url: '/erp/receipt/post/' + id, method: 'post' });
};

/** 红冲已过账的入库单（整单、不可逆；后端为 @RequestParam） */
export const reverseReceipt = (id: string | number, reason: string, reverseType: 'MISTAKE' | 'RETURN') => {
  return request({
    url: '/erp/receipt/reverse/' + id,
    method: 'post',
    params: { reason, reverseType }
  });
};
