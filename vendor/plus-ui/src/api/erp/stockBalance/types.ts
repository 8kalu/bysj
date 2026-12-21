export interface StockBalanceVO {
  /**
   * 主键
   */
  id: string | number;
  /**
   * 物料ID
   */
  itemId: string | number;
  /**
   * 仓库ID
   */
  warehouseId: string | number;
  /**
   * 批次号
   */
  batchNo: string;
  /**
   * 现有数量
   */
  qty: number;
  /**
   * 锁定数量
   */
  lockedQty: number;
}

export interface StockBalanceQuery extends PageQuery {
  /**
   * 物料ID
   */
  itemId?: string | number;
  /**
   * 仓库ID
   */
  warehouseId?: string | number;
  /**
   * 批次号
   */
  batchNo?: string;
  /**
   * 现有数量
   */
  qty?: number;
  /**
   * 锁定数量
   */
  lockedQty?: number;
  /**
   * 日期范围参数
   */
  params?: any;
}
