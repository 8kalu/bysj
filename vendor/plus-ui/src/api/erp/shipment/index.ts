import type { SoShipmentForm, SoShipmentItemVO, SoShipmentQuery, SoShipmentVO } from '@/api/erp/shipment/types';
import type { PageResult } from '@/api/types';
import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

/** 查询出库单列表 */
export const listShipment = (query?: SoShipmentQuery): AxiosPromise<PageResult<SoShipmentVO>> => {
  return request({ url: '/erp/shipment/list', method: 'get', params: query });
};

/** 查询出库单明细 */
export const listShipmentItems = (id: string | number): AxiosPromise<SoShipmentItemVO[]> => {
  return request({ url: '/erp/shipment/' + id + '/items', method: 'get' });
};

/** 新建出库单（草稿） */
export const addShipment = (data: SoShipmentForm) => {
  return request({ url: '/erp/shipment', method: 'post', data });
};

/** 无单出库（M2-04：不关联销售订单，草稿，不动库存、不释放预留） */
export const addUnorderedShipment = (data: any) => {
  return request({ url: '/erp/shipment/unordered', method: 'post', data });
};

/** 出库过账 */
export const postShipment = (id: string | number) => {
  return request({ url: '/erp/shipment/post/' + id, method: 'post' });
};

/** 红冲已过账的出库单（整单、不可逆；后端为 @RequestParam） */
export const reverseShipment = (id: string | number, reason: string, reverseType: 'MISTAKE' | 'RETURN') => {
  return request({
    url: '/erp/shipment/reverse/' + id,
    method: 'post',
    params: { reason, reverseType }
  });
};
