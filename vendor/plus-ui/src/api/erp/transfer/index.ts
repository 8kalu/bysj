import type { AxiosPromise } from '@/utils/api-types';
import request, { download } from '@/utils/request';
import type { TransferItemVO, TransferQuery, TransferSaveBo, TransferVO } from '@/api/erp/transfer/types';

/** 调拨单分页列表 */
export const listTransfer = (query: TransferQuery): AxiosPromise<any> => {
  return request({ url: '/erp/transfer/list', method: 'get', params: query });
};

/** 调拨单明细 */
export const listTransferItems = (id: number | string): AxiosPromise<TransferItemVO[]> => {
  return request({ url: `/erp/transfer/${id}/items`, method: 'get' });
};

/** 新建调拨单（草稿，不动库存） */
export const addTransfer = (data: TransferSaveBo): AxiosPromise<number> => {
  return request({ url: '/erp/transfer', method: 'post', data });
};

/** 过账：源仓出 + 目标仓入，单事务 */
export const postTransfer = (id: number | string): AxiosPromise<void> => {
  return request({ url: `/erp/transfer/post/${id}`, method: 'post' });
};

/** 红冲：两仓反向回退，单事务 */
export const reverseTransfer = (id: number | string, reason: string, reverseType: string): AxiosPromise<void> => {
  return request({
    url: `/erp/transfer/reverse/${id}`,
    method: 'post',
    params: { reason, reverseType }
  });
};

/** 按当前筛选条件导出明细 Excel */
export const exportTransfer = (query: TransferQuery, fileName: string) => {
  return download(
    '/erp/transfer/export',
    {
      transferNo: query.transferNo ?? undefined,
      fromWarehouseId: query.fromWarehouseId ?? undefined,
      toWarehouseId: query.toWarehouseId ?? undefined,
      status: query.status ?? undefined
    },
    fileName
  );
};

export type { TransferItemVO, TransferQuery, TransferSaveBo, TransferVO };
