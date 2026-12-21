/**
 * 销售出库相关类型
 */
export interface SoShipmentQuery {
  shipmentNo?: string;
  orderId?: number | string;
  status?: string;
  pageNum?: number;
  pageSize?: number;
}

export interface SoShipmentVO {
  id: number | string;
  shipmentNo: string;
  orderId: number | string;
  warehouseId: number | string;
  shipmentDate: string;
  status: string;
  trackingNo?: string;
  logisticsChannel?: string;
  postTime?: string;
  remark?: string;
  createTime?: string;
}

export interface SoShipmentItemVO {
  id: number | string;
  shipmentId: number | string;
  orderItemId: number | string;
  itemId: number | string;
  shouldQty: number;
  realQty: number;
  diffReason?: string;
}

export interface SoShipmentItemForm {
  orderItemId?: number | string;
  realQty: number;
  diffReason?: string;
}

export interface SoShipmentForm {
  orderId?: number | string;
  warehouseId?: number | string;
  shipmentDate?: string;
  trackingNo?: string;
  logisticsChannel?: string;
  remark?: string;
  items: SoShipmentItemForm[];
}
