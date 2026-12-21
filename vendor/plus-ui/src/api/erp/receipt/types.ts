/**
 * 采购入库相关类型
 */
export interface PoReceiptQuery {
  receiptNo?: string;
  orderId?: number | string;
  status?: string;
  pageNum?: number;
  pageSize?: number;
}

export interface PoReceiptVO {
  id: number | string;
  receiptNo: string;
  orderId: number | string;
  warehouseId: number | string;
  receiptDate: string;
  status: string;
  postTime?: string;
  remark?: string;
  createTime?: string;
}

export interface PoReceiptItemVO {
  id: number | string;
  receiptId: number | string;
  orderItemId: number | string;
  itemId: number | string;
  shouldQty: number;
  realQty: number;
  diffReason?: string;
}

export interface PoReceiptItemForm {
  orderItemId?: number | string;
  realQty: number;
  diffReason?: string;
}

export interface PoReceiptForm {
  orderId?: number | string;
  warehouseId?: number | string;
  receiptDate?: string;
  remark?: string;
  items: PoReceiptItemForm[];
}
