import type { AxiosPromise } from '@/utils/api-types';
import request, { download } from '@/utils/request';
import type { StatementQuery, SupplierStatementVo } from '@/api/erp/statement/types';

/** 按供应商 + 自然月查询本期应付（红冲按净额计入） */
export const getSupplierStatement = (query: StatementQuery): AxiosPromise<SupplierStatementVo> => {
  return request({ url: '/erp/statement/supplier', method: 'get', params: query });
};

/** 按当前筛选条件导出 Excel */
export const exportSupplierStatement = (query: StatementQuery, fileName: string) => {
  return download(
    '/erp/statement/export',
    { month: query.month, supplierId: query.supplierId ?? undefined },
    fileName
  );
};
