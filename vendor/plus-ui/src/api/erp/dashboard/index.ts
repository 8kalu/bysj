import type { AxiosPromise } from '@/utils/api-types';
import request from '@/utils/request';

export interface DashboardSummary {
  poStatus: Record<string, number>;
  soStatus: Record<string, number>;
  receiptDraft: number;
  shipmentDraft: number;
  poMonthAmount: number;
  soMonthAmount: number;
  overdueReceiptLines: number;
  stockAlertCount: number;
  stockAmount: number;
  recentPo: any[];
  recentSo: any[];
}

/** 首页看板汇总 */
export const getDashboard = (): AxiosPromise<DashboardSummary> => {
  return request({ url: '/erp/dashboard/summary', method: 'get' });
};

/** 库存预警明细 */
export const getStockAlerts = (): AxiosPromise<any[]> => {
  return request({ url: '/erp/dashboard/stock-alerts', method: 'get' });
};
