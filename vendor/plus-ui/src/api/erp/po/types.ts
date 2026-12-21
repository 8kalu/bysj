/**
 * 采购订单相关类型
 */

export interface PoOrderVO {
  id: string | number;
  orderNo: string;
  supplierId: string | number;
  orderDate: string;
  expectDate?: string;
  status: string;
  totalQty: number;
  totalAmount: number;
  currency: string;
  exchangeRate: number;
  amountBase: number;
  auditorId?: string | number;
  auditTime?: string;
  closeTime?: string;
  remark?: string;
  createBy?: string | number;
  createTime?: string;
}

export interface PoOrderItemVO {
  id: string | number;
  orderId: string | number;
  lineNo: number;
  itemId: string | number;
  qty: number;
  price: number;
  amount: number;
  expectDate?: string;
  receivedQty: number;
}

export interface PoOrderItemForm {
  itemId?: string | number;
  qty?: number;
  price?: number;
  expectDate?: string;
}

export interface PoOrderForm {
  supplierId?: string | number;
  orderDate?: string;
  expectDate?: string;
  currency?: string;
  exchangeRate?: number;
  remark?: string;
  items: PoOrderItemForm[];
}

export interface PoOrderQuery extends PageQuery {
  orderNo?: string;
  supplierId?: string | number;
  status?: string;
}

export interface PoReceiptVO {
  id: string | number;
  receiptNo: string;
  orderId: string | number;
  warehouseId: string | number;
  receiptDate: string;
  status: string;
  postTime?: string;
  remark?: string;
}

export interface PoReceiptItemVO {
  id: string | number;
  receiptId: string | number;
  orderItemId: string | number;
  itemId: string | number;
  shouldQty: number;
  realQty: number;
  diffReason?: string;
}
