/**
 * 库存流水相关类型
 */
export interface StockLogQuery {
  itemId?: number | string;
  warehouseId?: number | string;
  bizType?: string;
  bizNo?: string;
  beginTime?: string;
  endTime?: string;
  pageNum?: number;
  pageSize?: number;
}

export interface StockLogVO {
  id: number | string;
  itemId: number | string;
  warehouseId: number | string;
  batchNo?: string;
  bizType: string;
  bizNo?: string;
  changeQty: number;
  changeLocked: number;
  beforeQty: number;
  afterQty: number;
  beforeLocked: number;
  operatorId?: number | string;
  createTime?: string;
}
