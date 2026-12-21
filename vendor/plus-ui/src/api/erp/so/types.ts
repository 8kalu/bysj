/**
 * 销售订单相关类型
 */
export interface SoOrderQuery {
  orderNo?: string;
  customerId?: number | string;
  status?: string;
  pageNum?: number;
  pageSize?: number;
}

export interface SoOrderVO {
  id: number | string;
  orderNo: string;
  customerId: number | string;
  warehouseId: number | string;
  orderDate: string;
  expectDate?: string;
  status: string;
  currency?: string;
  totalAmount?: number;
  remark?: string;
  createTime?: string;
}

export interface SoOrderItemVO {
  id: number | string;
  orderId: number | string;
  itemId: number | string;
  qty: number;
  shippedQty: number;
  price: number;
  amount?: number;
}

export interface SoOrderItemForm {
  itemId?: number | string;
  qty: number;
  price: number;
}

export interface SoOrderForm {
  customerId?: number | string;
  warehouseId?: number | string;
  orderDate?: string;
  expectDate?: string;
  remark?: string;
  items: SoOrderItemForm[];
}
